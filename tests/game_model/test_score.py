"""One scoring calculation against hand-worked matches of the invented game."""

import unittest

from game_model import *
from game_model.score import LogError, score
from game_model.typecheck import FieldError
from game_model.serial import encode, season_from_json, season_to_json

from .helpers import example, happened, log, main_match, penalty, plus, without_gaps

BLUE, RED = Alliance.BLUE, Alliance.RED


def r_sources(s):
    return (s.get("src.x119"),)


def crates(opening: int, main: int) -> list:
    out = []
    if opening:
        out.append(happened("ach.crate-in-bin", "period.opening", opening))
    if main:
        out.append(happened("ach.crate-in-bin", "period.main", main))
    return out


class HandWorked(unittest.TestCase):
    def setUp(self):
        self.s = without_gaps()

    def test_main_match(self):
        """Catches a regression where main match no longer holds."""
        r = score(self.s, main_match())
        self.assertEqual(r.incomplete, [])
        self.assertEqual(r.alliances[BLUE].match_points, Points(79))
        self.assertEqual(r.alliances[BLUE].ranking_points, RankingPoints(4))
        self.assertEqual(r.alliances[RED].match_points, Points(3))
        self.assertEqual(r.alliances[RED].ranking_points, RankingPoints(0))
        self.assertIs(r.alliances[BLUE].result, Result.WIN)

    def test_threshold_below_at_above(self):
        """Catches a regression where threshold below at above no longer holds."""
        for opening, main, expect in ((0, 9, 0), (0, 10, 1), (0, 11, 1), (3, 4, 0), (3, 5, 1), (2, 6, 0)):
            r = score(self.s, log(crates(opening, main), []))
            got = r.alliances[BLUE].ranking_points - RankingPoints(2)  # minus the win
            self.assertEqual(got, RankingPoints(expect), (opening, main))

    def test_point_ceiling_below_at_above(self):
        """Catches a regression where point ceiling below at above no longer holds."""
        for main, expect in ((19, 57), (20, 60), (21, 60)):
            r = score(self.s, log(crates(0, main), []))
            self.assertEqual(r.alliances[BLUE].match_points, Points(expect), main)

    def test_points_threshold_and_count_ceiling(self):
        """Catches a regression where points threshold and count ceiling no longer holds."""
        two = [happened("ach.on-perch", "period.main", robot=r) for r in (1, 2)]
        one = two[:1]
        self.assertIn("ach.perch-bonus", score(self.s, log(two, [])).alliances[BLUE].reached)
        self.assertNotIn("ach.perch-bonus", score(self.s, log(one, [])).alliances[BLUE].reached)
        three = two + [happened("ach.on-perch", "period.main", robot=3)]
        self.assertEqual(score(self.s, log(three, [])).alliances[BLUE].match_points, Points(12))

    def test_tie_and_levels(self):
        """Catches a regression where tie and levels no longer holds."""
        r = score(self.s, log(crates(0, 1), crates(0, 1)))
        self.assertIs(r.alliances[BLUE].result, Result.TIE)
        self.assertEqual(r.alliances[BLUE].ranking_points, RankingPoints(1))
        p = score(self.s, log(crates(0, 1), crates(0, 1), level=MatchLevel.PLAYOFF))
        self.assertEqual(p.alliances[BLUE].ranking_points, RankingPoints(0))

    def test_penalty_points_go_to_the_opponent(self):
        """Catches a regression where penalty points go to the opponent no longer holds."""
        r = score(self.s, log([], [], blue_penalties=(penalty("pen.major", 2),)))
        self.assertEqual(r.alliances[RED].match_points, Points(14))
        self.assertEqual(r.alliances[BLUE].match_points, Points(0))

    def test_deemed_threshold_counts(self):
        """Catches a regression where deemed threshold counts no longer holds."""
        r = score(self.s, log([happened("ach.full-bin", None)], []))
        self.assertIn("ach.full-bin", r.alliances[BLUE].reached)

    def test_labels_do_not_change_numbers(self):
        """Catches a regression where labels do not change numbers no longer holds."""
        rows = season_to_json(self.s)
        for row in rows:
            row["label"] = "x"
        neutral = season_from_json(rows)
        a, b = score(self.s, main_match()), score(neutral, main_match())
        for side in Alliance:
            self.assertEqual(a.alliances[side].match_points, b.alliances[side].match_points)
            self.assertEqual(a.alliances[side].ranking_points, b.alliances[side].ranking_points)

    def test_disqualified_team(self):
        """Catches a regression where disqualified team no longer holds."""
        dq = Penalty(id="pen.dq", label="disqualified", sources=(self.s.get("src.x108"),),
                     points_to_opponent=Points(0), effect=PenaltyEffect.DISQUALIFIED)
        s = plus(self.s, dq)
        r = score(s, log(crates(0, 10), [], blue_penalties=(penalty("pen.dq", robot=1),)))
        self.assertEqual(r.alliances[BLUE].team_ranking_points[1], RankingPoints(0))
        self.assertEqual(r.alliances[BLUE].team_ranking_points[2], RankingPoints(3))
        p = score(s, log(crates(0, 10), [], blue_penalties=(penalty("pen.dq", robot=1),), level=MatchLevel.PLAYOFF))
        self.assertEqual(p.alliances[BLUE].match_points, Points(0))


class Refusals(unittest.TestCase):
    def test_gap_makes_it_incomplete(self):
        """Catches a regression where gap makes it incomplete no longer holds."""
        self.assertEqual(score(without_gaps(), main_match()).incomplete, [])  # control
        r = score(example(), main_match())
        self.assertTrue(r.incomplete)
        self.assertEqual(r.alliances, {})
        self.assertIn("gap.perch-height-points", r.text())

    def test_gap_stops_only_logs_that_use_its_rows(self):
        """Catches a regression where gap stops only logs that use its rows no longer holds."""
        quiet = log([happened("ach.left-start", "period.opening", robot=1)], [])  # no perching: the gap's award unused
        r = score(example(), quiet)
        self.assertEqual(r.incomplete, [])
        self.assertEqual(r.alliances[BLUE].match_points, Points(2))
        perched = log([happened("ach.on-perch", "period.main", robot=1)], [])
        self.assertTrue(score(example(), perched).incomplete)  # control: a perched robot uses it

    def test_piece_state_scoring_event_scores_like_any_event(self):
        """Catches a regression where piece state scoring event scores like any event no longer holds."""
        clean = log(crates(0, 2) + [happened("ach.clean-crate-in-bin", "period.main", 2)], [])
        self.assertEqual(score(without_gaps(), clean).alliances[BLUE].match_points, Points(8))
        self.assertEqual(score(without_gaps(), log(crates(0, 2), [])).alliances[BLUE].match_points,
                         Points(6))  # control: no clean crates, no extra point

    def test_unresolved_dispute_refuses(self):
        """Catches a regression where unresolved dispute refuses no longer holds."""
        s = without_gaps()
        a, b = s.get("src.x104"), s.get("src.x105")
        d = Dispute(id="dispute.bin", label="bin", sources=(a, b), about=s.get("award.bin-main"), field_name="value",
                    followed=a, overruled=b, overruled_says="4 points", treatment=Treatment.UNRESOLVED)
        self.assertTrue(score(plus(s, d), main_match()).incomplete)

    def test_bad_log(self):
        """Catches a regression where bad log no longer holds."""
        with self.assertRaises(LogError):
            score(without_gaps(), log([happened("ach.on-perch", "period.main")], []))  # robot missing
        with self.assertRaises(LogError):
            score(without_gaps(), log([happened("ach.nothing", "period.main")], []))


class Context(unittest.TestCase):
    """Values that depend on the kind of event, a third kind of credit, and a state the scorer must be in."""

    def setUp(self):
        self.s = without_gaps()

    def full_bin(self, opening: int, main: int, events: tuple) -> RankingPoints:
        r = score(self.s, log(crates(opening, main), [], events=events))
        return r.alliances[BLUE].ranking_points - RankingPoints(2)  # minus the win

    def test_threshold_by_kind_of_event(self):
        # By hand (X106): 10, or 8 after the early start; at championships 12, or 10 after the early start.
        """Catches a regression where threshold by kind of event no longer holds."""
        other, champs = ("event.other",), ("event.championship",)
        for opening, main, events, expect in ((0, 10, other, 1), (0, 10, champs, 0), (0, 12, champs, 1),
                                              (3, 5, other, 1), (3, 5, champs, 0), (3, 7, champs, 1), (3, 6, champs, 0)):
            self.assertEqual(self.full_bin(opening, main, events), RankingPoints(expect), (opening, main, events))

    def test_no_event_named_gives_no_number(self):
        """Catches a regression where no event named gives no number no longer holds."""
        r = score(self.s, log(crates(0, 10), [], events=()))
        self.assertIn("ach.full-bin", r.incomplete[0])
        self.assertIn("MatchLog.events", r.text())
        self.assertEqual(score(self.s, log(crates(0, 10), [])).incomplete, [])  # control: an event is named

    def test_threshold_not_stated_at_an_event(self):
        """Catches a regression where threshold not stated at an event no longer holds."""
        full = self.s.get("ach.full-bin")
        champs = self.s.get("event.championship")
        test = CountAtLeast(counts=full.test.counts, at_least=Count(10), whose=Whose.OWN,
                            instead=(OtherThreshold(at_least=Blank.NOT_STATED, if_reached=(), events=(champs,)),))
        s = season_from_json([r if r["id"] != full.id else dict(r, test=encode(test)) for r in season_to_json(self.s)])
        r = score(s, log(crates(0, 10), [], events=("event.championship",)))
        self.assertTrue(r.incomplete)
        self.assertEqual(r.untold, ["ranking points"])  # only the ranking point threshold is unknown
        self.assertEqual(r.alliances[BLUE].match_points, Points(30))  # 10 crates at 3: match points stand
        self.assertIn("ranking points not told", r.text())
        self.assertFalse(score(s, log(crates(0, 10), [])).incomplete)  # control: at other events it is 10
        lines = {rid for rid, _, _ in r.alliances[BLUE].lines}
        self.assertIn("award.win", lines)  # the win's ranking points do not depend on the untold threshold
        self.assertNotIn("award.full-bin", lines)  # control: the untold one is never given as a number

    def test_a_count_of_an_award_counts_only_its_periods(self):
        # X106 early start: 3 crates in Opening, counted through the Opening award.
        """Catches a regression where a count of an award counts only its periods no longer holds."""
        reached = lambda o, m: "ach.early-start" in score(self.s, log(crates(o, m), [])).alliances[BLUE].reached
        self.assertTrue(reached(3, 0))
        self.assertFalse(reached(0, 3))  # control: in Main they are not counted
        self.assertFalse(reached(2, 5))

    def test_a_state_only_one_alliance_holds(self):
        """Catches a regression where a state only one alliance holds no longer holds."""
        led = Achievement(id="ach.led-opening", label="led the opening", sources=r_sources(self.s),
                          actor=Actor.ALLIANCE, test=Observed(nature=Nature.STATE, judged_by=Judge.FIELD_SYSTEM,
                                                              involves=(), one_alliance=True))
        s = plus(self.s, led)
        mark = happened("ach.led-opening", "period.opening")
        self.assertFalse(score(s, log([mark], [])).incomplete)  # control: one alliance holds it
        with self.assertRaises(LogError) as e:
            score(s, log([mark], [mark]))
        self.assertIn("one_alliance", str(e.exception))
        with self.assertRaises(FieldError):  # only an alliance state compares the alliances
            Achievement(id="ach.x", label="x", sources=r_sources(self.s), actor=Actor.ROBOT,
                        test=Observed(nature=Nature.STATE, judged_by=Judge.OFFICIALS, involves=(), one_alliance=True))

    def test_unknown_event_is_a_log_error(self):
        """Catches a regression where unknown event is a log error no longer holds."""
        with self.assertRaises(LogError):
            score(self.s, log([], [], events=("event.nowhere",)))

    def test_other_credit_is_kept_apart(self):
        # By hand (X107): both alliances put at least 5 crates in: every team 1 assist credit, no extra RP.
        """Catches a regression where other credit is kept apart no longer holds."""
        both = score(self.s, log(crates(0, 5), crates(0, 5)))
        self.assertEqual(both.alliances[BLUE].other_credit, OtherCredit(1))
        self.assertEqual(both.alliances[RED].other_credit, OtherCredit(1))
        self.assertEqual(both.alliances[BLUE].ranking_points, RankingPoints(1))  # the tie only
        self.assertIn("1 credits for each team", both.text())
        one = score(self.s, log(crates(0, 5), crates(0, 4)))
        self.assertEqual(one.alliances[BLUE].other_credit, OtherCredit(0))  # control: one alliance short
        with self.assertRaises(TypeError):
            OtherCredit(1) + RankingPoints(1)

    def test_state_condition_needs_the_state_in_the_log(self):
        """Catches a regression where state condition needs the state in the log no longer holds."""
        surged = [happened("ach.surge", "period.main"), happened("ach.surged-crate", "period.main", 3),
                  happened("ach.crate-in-vault", "period.main", 2)]
        r = score(self.s, log(crates(0, 3) + surged, []))
        self.assertEqual(r.alliances[BLUE].match_points, Points(9 + 6))  # 3 crates at 3, plus 2 more each
        with self.assertRaises(LogError) as e:  # the surged crates without a surge: never counted silently
            score(self.s, log(crates(0, 3) + surged[1:], []))
        self.assertIn("ach.surge", str(e.exception))

    def test_store_gives_out_only_what_was_put_in(self):
        # By hand (X119): a surge needs and uses 2 stored crates. 2 stored, 1 surge: fine; 3 stored, 2 surges: refused.
        """Catches a regression where store gives out only what was put in no longer holds."""
        vault = lambda n: happened("ach.crate-in-vault", "period.main", n)
        r = score(self.s, log([vault(2), happened("ach.surge", "period.main")], []))
        self.assertIn("store.vault: 2 put in, 2 used", r.text())
        with self.assertRaises(LogError) as e:
            score(self.s, log([vault(3), happened("ach.surge", "period.main", 2)], []))
        self.assertIn("store.vault", str(e.exception))
        with self.assertRaises(FieldError):  # a store is the alliance's or a robot's
            Store(id="store.x", label="x", sources=r_sources(self.s), holder=Actor.PIECE, fills=(self.s.get("ach.crate-in-vault"),),
                  most=Count(2), used_by=(Use(achievement=self.s.get("ach.surge"), count=Count(2)),))


if __name__ == "__main__":
    unittest.main()
