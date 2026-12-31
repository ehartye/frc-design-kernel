"""Weighted count thresholds (WeightedCount), repeating count thresholds (CountAtLeast.repeats), and
point-deducting penalties (Penalty.points_deducted / PenaltyEffect.POINTS_DEDUCTED)."""

import unittest

from game_model import *
from game_model.answers import answers
from game_model.comply import cost
from game_model.referee_index import Index
from game_model.score import _Scorer, score, unscorable
from game_model.snapshots import read_snapshot, snapshot_text
from game_model.typecheck import FieldError
from game_model.validate import validate

from .helpers import happened, log, penalty, plus, without_gaps

BLUE, RED = Alliance.BLUE, Alliance.RED
QUAL = MatchLevel.QUALIFICATION


class WeightedCounts(unittest.TestCase):
    def setUp(self):
        self.s = without_gaps()
        self.src = self.s.get("src.x144")
        self.crate = self.s.get("ach.crate-in-bin")
        self.minor = self.s.get("pen.minor")
        self.main = self.s.get("period.main")

    def test_weighted_count_rejects_zero_and_all_negative(self):
        """Catches WeightedCount accepting a zero weight or CountAtLeast allowing no positive contributor."""
        WeightedCount(item=self.crate, weight=1)  # control: positive allowed
        WeightedCount(item=self.minor, weight=-1)  # control: negative allowed
        with self.assertRaisesRegex(FieldError, "non-zero"):
            WeightedCount(item=self.crate, weight=0)
        with self.assertRaisesRegex(FieldError, "positive contributor"):
            CountAtLeast(
                counts=(WeightedCount(item=self.minor, weight=-1),),
                at_least=Count(1),
                whose=Whose.OWN,
            )

    def test_positive_and_negative_weights_and_penalty_adjustment(self):
        """Catches WeightedCount ignoring positive multipliers, negative weights, or penalty counts in scoring."""
        ach = Achievement(
            id="ach.weighted-goal",
            label="weighted goal",
            sources=(self.src,),
            actor=Actor.ALLIANCE,
            test=CountAtLeast(
                counts=(
                    WeightedCount(item=self.crate, weight=2),
                    WeightedCount(item=self.minor, weight=-1),
                ),
                at_least=Count(5),
                whose=Whose.OWN,
            ),
        )
        s = plus(self.s, ach)
        # 3 crates * 2 - 1 minor = 5 >= 5 -> reached
        r_hit = score(s, log([happened("ach.crate-in-bin", "period.main", 3)], [],
                             blue_penalties=(penalty("pen.minor", 1),)))
        self.assertIn("ach.weighted-goal", r_hit.alliances[BLUE].reached)
        # Control: 3 crates * 2 - 2 minors = 4 < 5 -> not reached
        r_miss = score(s, log([happened("ach.crate-in-bin", "period.main", 3)], [],
                              blue_penalties=(penalty("pen.minor", 2),)))
        self.assertNotIn("ach.weighted-goal", r_miss.alliances[BLUE].reached)

    def test_gap_propagates_through_weighted_count(self):
        """Catches unscorable() failing to unwrap WeightedCount when propagating a Gap to a threshold."""
        ach = Achievement(
            id="ach.weighted-gap",
            label="weighted gap",
            sources=(self.src,),
            actor=Actor.ALLIANCE,
            test=CountAtLeast(
                counts=(WeightedCount(item=self.crate, weight=2),),
                at_least=Count(2),
                whose=Whose.OWN,
            ),
        )
        s = plus(self.s, ach)
        self.assertIn("ach.weighted-gap", unscorable(s, {"ach.crate-in-bin"}))
        self.assertNotIn("ach.weighted-gap", unscorable(s, {"ach.early-start"}))  # control
        # Gap on a Penalty referenced via WeightedCount also propagates
        ach_pen = Achievement(
            id="ach.weighted-pen-gap",
            label="weighted pen gap",
            sources=(self.src,),
            actor=Actor.ALLIANCE,
            test=CountAtLeast(
                counts=(self.crate, WeightedCount(item=self.minor, weight=-1)),
                at_least=Count(1),
                whose=Whose.OWN,
            ),
        )
        s_pen = plus(self.s, ach_pen)
        self.assertIn("ach.weighted-pen-gap", unscorable(s_pen, {"pen.minor"}))

    def test_referee_index_unwraps_weighted_count(self):
        """Catches Index.counted missing an Achievement wrapped inside WeightedCount."""
        ach = Achievement(
            id="ach.weighted-idx",
            label="weighted idx",
            sources=(self.src,),
            actor=Actor.ALLIANCE,
            test=CountAtLeast(
                counts=(WeightedCount(item=self.crate, weight=3),),
                at_least=Count(3),
                whose=Whose.OWN,
            ),
        )
        idx = Index(plus(self.s, ach), None)
        self.assertIn("ach.crate-in-bin", idx.counted)


class RepeatingCounts(unittest.TestCase):
    def setUp(self):
        self.s = without_gaps()
        self.src = self.s.get("src.x144")
        self.crate = self.s.get("ach.crate-in-bin")
        self.minor = self.s.get("pen.minor")
        self.main = self.s.get("period.main")

    def test_repeats_rejects_each_and_each_alliance(self):
        """Catches CountAtLeast(repeats=True) failing to require each=False and whose=Whose.OWN."""
        shelf1 = self.s.get("ach.crate-on-shelf-1")
        shelf2 = self.s.get("ach.crate-on-shelf-2")
        CountAtLeast(counts=(self.crate,), at_least=Count(3), whose=Whose.OWN, repeats=True)  # control
        with self.assertRaisesRegex(FieldError, "repeats=True"):
            CountAtLeast(counts=(shelf1, shelf2), at_least=Count(3), whose=Whose.OWN, each=True, repeats=True)
        with self.assertRaisesRegex(FieldError, "repeats=True"):
            CountAtLeast(counts=(self.crate,), at_least=Count(3), whose=Whose.EACH_ALLIANCE, repeats=True)

    def test_floor_division_partial_remainder_and_negative_clamp(self):
        """Catches repeating threshold failing to floor-divide, count remainders, or clamp negative totals to 0."""
        rep = Achievement(
            id="ach.batch",
            label="batch",
            sources=(self.src,),
            actor=Actor.ALLIANCE,
            test=CountAtLeast(
                counts=(self.crate, WeightedCount(item=self.minor, weight=-2)),
                at_least=Count(3),
                whose=Whose.OWN,
                repeats=True,
            ),
        )
        aw = Award(
            id="aw.batch",
            label="batch bonus",
            sources=(self.src,),
            achievement=rep,
            value=Points(4),
            during=(),
            assessed=CheckedAt(at=Instant(150), reached_by=Blank.NOT_APPLICABLE, any_moment=False),
            levels=(QUAL,),
        )
        downstream = Achievement(
            id="ach.two-batches",
            label="two batches",
            sources=(self.src,),
            actor=Actor.ALLIANCE,
            test=CountAtLeast(counts=(rep,), at_least=Count(2), whose=Whose.OWN),
        )
        s = plus(self.s, rep, aw, downstream)
        # 8 crates, 0 minors -> 8 // 3 = 2 batches (remainder 2 ignored), 8 pts, downstream reached
        r2 = score(s, log([happened("ach.crate-in-bin", "period.main", 8)], []))
        self.assertEqual(r2.alliances[BLUE].match_points, Points(24 + 8))
        self.assertIn("ach.two-batches", r2.alliances[BLUE].reached)
        # 5 crates, 0 minors -> 5 // 3 = 1 batch, downstream not reached (control)
        r1 = score(s, log([happened("ach.crate-in-bin", "period.main", 5)], []))
        self.assertEqual(r1.alliances[BLUE].match_points, Points(15 + 4))
        self.assertNotIn("ach.two-batches", r1.alliances[BLUE].reached)
        # 1 crate, 3 minors -> 1 - 6 = -5 -> clamped to 0 times (never negative)
        sc = _Scorer(s, log([happened("ach.crate-in-bin", "period.main", 1)], [],
                            blue_penalties=(penalty("pen.minor", 3),)))
        self.assertEqual(sc.times(BLUE, rep), 0)

    def test_answers_serialization_and_snapshot_roundtrip(self):
        """Catches WeightedCount or repeats=True failing snapshot round-trip or omitting repeats in answers."""
        rep = Achievement(
            id="ach.rep-ans",
            label="rep ans",
            term="Repeated Batch",
            sources=(self.src,),
            actor=Actor.ALLIANCE,
            test=CountAtLeast(
                counts=(WeightedCount(item=self.crate, weight=2),),
                at_least=Count(4),
                whose=Whose.OWN,
                repeats=True,
            ),
        )
        aw = Award(
            id="aw.rep-ans",
            label="rep ans award",
            term="Repeated Batch Award",
            sources=(self.src,),
            achievement=rep,
            value=Points(5),
            during=(),
            assessed=CheckedAt(at=Instant(150), reached_by=Blank.NOT_APPLICABLE, any_moment=False),
            levels=(QUAL,),
        )
        import tempfile
        from pathlib import Path
        s = plus(self.s, rep, aw)
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "snap.json"
            p.write_text(snapshot_text(s), encoding="utf-8")
            reloaded = read_snapshot(p)
        doc = answers(reloaded)
        entry = next(x for x in doc["scoring"]["awards"] if x["term"] == "Repeated Batch Award")
        self.assertTrue(entry["threshold"]["repeats"])
        self.assertEqual(entry["threshold"]["counts"][0]["weighted_count"]["weight"], 2)


class PointDeductions(unittest.TestCase):
    def setUp(self):
        self.s = without_gaps()
        self.src = self.s.get("src.x144")

    def _with_deduction(self, amount: int = 4):
        ded = Penalty(
            id="pen.deduct",
            label="deduction",
            sources=(self.src,),
            points_to_opponent=Points(0),
            effect=PenaltyEffect.POINTS_DEDUCTED,
            points_deducted=Points(amount),
        )
        return plus(self.s, ded), ded

    def test_deduction_subtracts_and_floors_at_zero(self):
        """Catches points_deducted failing to subtract from own score, floor at 0, or emit a deduction line."""
        s, _ = self._with_deduction(4)
        # Blue has 2 crates = 6 pts, minus 4 = 2 pts; Red stays 0 pts (no points_to_opponent)
        r = score(s, log([happened("ach.crate-in-bin", "period.main", 2)], [],
                         blue_penalties=(penalty("pen.deduct", 1),)))
        self.assertEqual(r.alliances[BLUE].match_points, Points(2))
        self.assertEqual(r.alliances[RED].match_points, Points(0))
        self.assertTrue(any(rid == "pen.deduct" and amt == Points(-4) for rid, _, amt in r.alliances[BLUE].lines))
        self.assertFalse(any("pen.deduct" in n for n in r.alliances[BLUE].notes))
        # Floor at 0 when deducted exceeds earned: 6 - 8 -> 0
        r0 = score(s, log([happened("ach.crate-in-bin", "period.main", 2)], [],
                          blue_penalties=(penalty("pen.deduct", 2),)))
        self.assertEqual(r0.alliances[BLUE].match_points, Points(0))

    def test_validate_penalty_controls(self):
        """Catches validate._penalties missing invalid POINTS_DEDUCTED, POINTS_TO_OPPONENT, or negative values."""
        s_ok, _ = self._with_deduction(5)
        self.assertEqual([p for p in validate(s_ok) if p.check == "penalty"], [])  # control: valid
        bad_zero_ded = Penalty(id="pen.b1", label="b1", sources=(self.src,), points_to_opponent=Points(0),
                               effect=PenaltyEffect.POINTS_DEDUCTED, points_deducted=Points(0))
        bad_both_ded = Penalty(id="pen.b2", label="b2", sources=(self.src,), points_to_opponent=Points(2),
                               effect=PenaltyEffect.POINTS_DEDUCTED, points_deducted=Points(3))
        bad_both_opp = Penalty(id="pen.b3", label="b3", sources=(self.src,), points_to_opponent=Points(2),
                               effect=PenaltyEffect.POINTS_TO_OPPONENT, points_deducted=Points(3))
        bad_zero_opp = Penalty(id="pen.b4", label="b4", sources=(self.src,), points_to_opponent=Points(0),
                               effect=PenaltyEffect.POINTS_TO_OPPONENT)
        bad_neg = Penalty(id="pen.b5", label="b5", sources=(self.src,), points_to_opponent=Points(0),
                          effect=PenaltyEffect.POINTS_DEDUCTED, points_deducted=Points(-2))
        s_bad = plus(self.s, bad_zero_ded, bad_both_ded, bad_both_opp, bad_zero_opp, bad_neg)
        flagged = {p.row for p in validate(s_bad) if p.check == "penalty"}
        self.assertEqual(flagged, {"pen.b1", "pen.b2", "pen.b3", "pen.b4", "pen.b5"})

    def test_comply_cost_includes_deducted_points(self):
        """Catches comply.cost ignoring points_deducted or misformatting deduction lines."""
        s, ded = self._with_deduction(5)
        req = Requirement(
            id="req.ded-test",
            label="ded test",
            sources=(self.src,),
            actor=s.get("thing.robot"),
            must=Must.MUST_NOT,
            involves=(),
            excludes=(),
            demands=(),
            conditions=(),
            allowance=(),
            when=(Stage.WHOLE_MATCH,),
            judged_by=Judge.OFFICIALS,
            consequences=(Tier(
                when=(),
                applies_if=(),
                stated="",
                combine=Combine.REPLACE,
                effects=(Sanction(penalty=ded, times=Times.ONCE, whom=Whom.VIOLATING_ALLIANCE),),
            ),),
        )
        s = plus(s, req)
        c = cost(s, req)
        self.assertEqual(c.opponent_points, Points(5))
        self.assertTrue(any("loses 5 match points" in line for line in c.lines))
        # Control: opponent-only penalty keeps exact existing wording
        minor = s.get("pen.minor")
        req_opp = Requirement(
            id="req.opp-test",
            label="opp test",
            sources=(self.src,),
            actor=s.get("thing.robot"),
            must=Must.MUST_NOT,
            involves=(),
            excludes=(),
            demands=(),
            conditions=(),
            allowance=(),
            when=(Stage.WHOLE_MATCH,),
            judged_by=Judge.OFFICIALS,
            consequences=(Tier(
                when=(),
                applies_if=(),
                stated="",
                combine=Combine.REPLACE,
                effects=(Sanction(penalty=minor, times=Times.ONCE, whom=Whom.VIOLATING_ALLIANCE),),
            ),),
        )
        s = plus(s, req_opp)
        co = cost(s, req_opp)
        self.assertEqual(co.opponent_points, Points(3))
        self.assertTrue(any("opponent gets 3 match points" in line for line in co.lines))


if __name__ == "__main__":
    unittest.main()
