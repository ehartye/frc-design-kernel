"""Scoring faults found by hand-scored match logs: a bare score under an open dispute, a line credited to a
period no award pays, and a ceiling of one piece in each copy of a target."""

import unittest
from dataclasses import replace

from game_model import *
from game_model.readings import each_reading, readings
from game_model.score import LogError, score
from game_model.typecheck import FieldError

from .helpers import happened, log, plus, without_gaps

BLUE = Alliance.BLUE


def high_perch_log():
    """Blue robot 1 on its perch, which is set high: 6 + 4 points."""
    return log([happened("ach.perch-set-high", "period.main"), happened("ach.on-perch", "period.main", robot=1),
                happened("ach.on-high-perch", "period.main", robot=1)], [])


class OpenDispute(unittest.TestCase):
    def setUp(self):
        self.s = without_gaps()
        a, b = self.s.get("src.x142"), self.s.get("src.x105")
        state = self.s.get("ach.perch-set-high")
        other = Observed(nature=Nature.STATE, judged_by=Judge.FIELD_SYSTEM, involves=state.test.involves)
        self.dispute = Dispute(id="dispute.setting", label="who sets it", sources=(a, b), about=state,
                               field_name="test", followed=a, overruled=b, overruled_says="the field sets it",
                               treatment=Treatment.UNRESOLVED, overruled_value=other)

    def test_bare_score_refuses_a_disputed_condition(self):
        """Catches the bare scoring call giving totals while an open dispute touches a state that a paid
        achievement needs (criterion 7): the disputed row earns nothing itself, so nothing was withheld. Control:
        the same log without the dispute gives one result."""
        clean = score(self.s, high_perch_log())
        self.assertEqual(clean.incomplete, [])
        self.assertEqual(clean.alliances[BLUE].match_points, Points(10))  # control
        disputed = score(plus(self.s, self.dispute), high_perch_log())
        self.assertEqual(disputed.alliances, {})
        self.assertTrue(any("dispute.setting" in n for n in disputed.incomplete), disputed.incomplete)
        self.assertIn("INCOMPLETE", disputed.text())

    def test_each_reading_still_scores(self):
        """Catches the refusal reaching the readings: each reading settles the dispute (Season.settled), so every
        reading gives its numbers, marked as one result when they agree. Control: with no open dispute there are
        no readings, and the one result is not marked as agreeing readings."""
        self.assertEqual(readings(self.s), [])  # control
        self.assertNotIn("every reading gives this result",
                         each_reading(self.s, lambda x: score(x, high_perch_log()).text()))  # control
        s = plus(self.s, self.dispute)
        self.assertEqual(len(readings(s)), 2)
        for _, variant in readings(s):
            self.assertEqual(score(variant, high_perch_log()).alliances[BLUE].match_points, Points(10))
        self.assertIn("every reading gives this result", each_reading(s, lambda x: score(x, high_perch_log()).text()))


class UnpaidPeriod(unittest.TestCase):
    def setUp(self):
        self.s = without_gaps()

    def notes(self, line):
        return score(self.s, log([line], [])).alliances[BLUE].notes

    def test_a_line_no_award_pays_is_reported(self):
        """Catches a log line credited to a period that no award of its achievement pays (criterion 8): it scored
        0 without a word, so a slip could not be told from an intended zero. Control: the same line under a period
        its award pays."""
        unpaid = self.notes(happened("ach.crate-in-bin", "period.closing", 2))
        self.assertTrue(any("ach.crate-in-bin" in n and "period.closing" in n for n in unpaid), unpaid)
        paid = self.notes(happened("ach.crate-in-bin", "period.main", 2))
        self.assertFalse(any("period.main" in n for n in paid), paid)  # control

    def test_a_state_no_award_pays_at_all_is_not_reported(self):
        """Catches noise: a state that only other achievements need (it has no Award) is listed for them, never
        to be paid, so it is not reported. Control: a line its award does not pay in that period is reported, so
        the notes are searched."""
        quiet = self.notes(happened("ach.perch-set-high", "period.main"))
        self.assertFalse(any("ach.perch-set-high" in n for n in quiet), quiet)
        loud = self.notes(happened("ach.crate-in-bin", "period.closing"))
        self.assertTrue(any("ach.crate-in-bin" in n for n in loud), loud)  # control


class PerCopyCeiling(unittest.TestCase):
    """An invented target with three copies per alliance, each holding one crate at most."""

    def setUp(self):
        s = without_gaps()
        x, field = s.get("src.x104"), s.get("thing.field")
        self.cubby = Thing(id="thing.cubby", label="cubby", sources=(x,), kind=ThingKind.FIXED_STRUCTURE,
                           belongs=Belonging.EACH_ALLIANCE, copies=Count(3), part_of=(field,), term="CUBBY")
        crate = s.get("piece.crate")
        self.ach = Achievement(id="ach.crate-in-cubby", label="crate in a cubby", sources=(x,), actor=Actor.ALLIANCE,
                               test=Observed(nature=Nature.EVENT, judged_by=Judge.OFFICIALS,
                                             involves=(Copy(of=crate, side=Side.ANY), Copy(of=self.cubby, side=Side.OWN))))
        self.award = Award(id="award.crate-in-cubby", label="crate in a cubby", sources=(x,), achievement=self.ach,
                           value=Points(5), during=(s.get("period.main"),), assessed=CountedUntil(until=Instant(120)),
                           levels=(MatchLevel.QUALIFICATION, MatchLevel.PLAYOFF), credit_event=CreditEvent.ENTERED,
                           term="CUBBY CRATE")
        self.cap = Cap(id="cap.cubby", label="one per cubby", sources=(x,), over=(self.award,),
                       per=CapScope.EACH_ALLIANCE, most=Count(1), each_copy_of=self.cubby)
        self.capped = plus(s, self.cubby, self.ach, self.award, self.cap)
        self.open = plus(s, self.cubby, self.ach, self.award)

    def lines(self, *copies):
        return [happened("ach.crate-in-cubby", "period.main", n, copy=c) for c, n in copies]

    def test_a_ceiling_can_use_a_group_with_its_own_numbered_copies(self):
        """Rejects a grouping with no copy namespace and preserves a counted group's shared namespace."""
        first = replace(self.cubby, copies=Count(1))
        other = replace(first, id="thing.other-cubby")
        group = Thing(id="thing.cubby-group", label="cubby group", sources=self.cubby.sources,
                      kind=ThingKind.GROUPING, belongs=Belonging.EACH_ALLIANCE, copies=Blank.NOT_APPLICABLE,
                      part_of=(), members=(first, other))
        self.assertEqual(replace(self.cap, each_copy_of=other).each_copy_of, other)
        with self.assertRaisesRegex(FieldError, "numbered copies"):
            replace(self.cap, each_copy_of=group)
        numbered = replace(group, copies=Count(2), ordered_by=group.sources)
        achievement = replace(self.ach, test=replace(self.ach.test, involves=(
            self.ach.test.involves[0], Copy(of=numbered, side=Side.OWN))))
        award = replace(self.award, achievement=achievement)
        cap = replace(self.cap, over=(award,), each_copy_of=numbered)
        season = plus(without_gaps(), first, other, numbered, achievement, award, cap)
        scored = score(season, log(self.lines((1, 1), (1, 1), (2, 1)), []))
        self.assertEqual(scored.alliances[BLUE].match_points, Points(10))

    def test_one_per_copy(self):
        """Catches a ceiling of one piece per copy that the model could not hold (criterion 9): three crates in
        three cubbies pay 15, and a fourth crate in a cubby already holding one is capped and reported. Control:
        without the per-copy ceiling all four pay."""
        three = score(self.capped, log(self.lines((1, 1), (2, 1), (3, 1)), []))
        self.assertEqual(three.alliances[BLUE].match_points, Points(15))
        four = score(self.capped, log(self.lines((1, 1), (2, 2), (3, 1)), []))
        self.assertEqual(four.alliances[BLUE].match_points, Points(15))
        self.assertTrue(any("cap.cubby" in n and "copy 2" in n for n in four.alliances[BLUE].notes),
                        four.alliances[BLUE].notes)
        plain = [happened("ach.crate-in-cubby", "period.main", 2), happened("ach.crate-in-cubby", "period.main", 2)]
        self.assertEqual(score(self.open, log(plain, [])).alliances[BLUE].match_points, Points(20))  # control

    def test_a_gap_on_a_capped_award_still_withholds(self):
        """Catches the per-copy ceiling skipping the check that a gap touches an award it covers: with the ceiling
        over an opening award and a main award, a gap on the main award must withhold its totals although the
        ceiling was worked out from the opening award. Control: without the gap the same log scores."""
        s = without_gaps()
        x = s.get("src.x104")
        opening = Award(id="award.crate-in-cubby-opening", label="crate in a cubby", sources=(x,),
                        achievement=self.ach, value=Points(8), during=(s.get("period.opening"),),
                        assessed=CountedUntil(until=Instant(20)), levels=(MatchLevel.QUALIFICATION, MatchLevel.PLAYOFF),
                        credit_event=CreditEvent.ENTERED, term="CUBBY CRATE")
        cap = Cap(id="cap.cubby", label="one per cubby", sources=(x,), over=(opening, self.award),
                  per=CapScope.EACH_ALLIANCE, most=Count(1), each_copy_of=self.cubby)
        both = plus(s, self.cubby, self.ach, opening, self.award, cap)
        gap = Gap(id="gap.cubby", label="cubby points", sources=(x,), touches=(self.award,),
                  missing="invented: a fact no row can hold")
        line = log(self.lines((1, 1)), [])
        self.assertEqual(score(both, line).alliances[BLUE].match_points, Points(5))  # control
        self.assertEqual(score(plus(both, gap), line).alliances, {})

    def test_the_log_names_each_copy(self):
        """Catches a log a per-copy ceiling cannot be applied to: a line with no copy, a copy past the thing's
        copies, or a copy on a line no per-copy ceiling reads."""
        with self.assertRaisesRegex(LogError, "copy"):
            score(self.capped, log([happened("ach.crate-in-cubby", "period.main", 1)], []))
        with self.assertRaisesRegex(LogError, "copy"):
            score(self.capped, log(self.lines((4, 1)), []))
        with self.assertRaisesRegex(LogError, "copy"):
            score(self.capped, log([happened("ach.crate-in-bin", "period.main", 1, copy=1)], []))
        score(self.capped, log(self.lines((3, 1)), []))  # control

    def test_the_log_reads_copy_from_json(self):
        """Catches a JSON log whose copy number is dropped on reading."""
        import json
        import tempfile
        from pathlib import Path
        from game_model.score import read_log
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "log.json"
            p.write_text(json.dumps({"level": "QUALIFICATION", "alliances": [
                {"alliance": "BLUE", "happened": [{"achievement": "ach.crate-in-cubby", "period": "period.main",
                                                   "count": 1, "copy": 2}]}, {"alliance": "RED"}]}), encoding="utf-8")
            self.assertEqual(read_log(p).alliances[0].happened[0].copy, 2)
            p.write_text(json.dumps({"level": "QUALIFICATION", "alliances": [
                {"alliance": "BLUE", "happened": [{"achievement": "ach.crate-in-bin", "period": "period.main"}]},
                {"alliance": "RED"}]}), encoding="utf-8")
            self.assertIs(read_log(p).alliances[0].happened[0].copy, Blank.NOT_APPLICABLE)  # control: no copy


if __name__ == "__main__":
    unittest.main()
