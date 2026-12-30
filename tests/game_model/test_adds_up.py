"""Penalties that add up within a match (AddsUp), one number on each of several counts (CountAtLeast.each),
and the cost tool's hints. Every case is worked by hand from the invented example's X144 and X118."""

import unittest

from game_model import *
from game_model.comply import cost
from game_model.score import LogError, MatchLog, score
from game_model.typecheck import FieldError

from .helpers import NA, example, happened, log, penalty, without_gaps

BLUE, RED = Alliance.BLUE, Alliance.RED
PLAYOFF = MatchLevel.PLAYOFF


def crates(n: int) -> list:
    return [happened("ach.crate-in-bin", "period.main", n)] if n else []


class CardsAddUp(unittest.TestCase):
    def setUp(self):
        self.s = without_gaps()

    def test_second_card_disqualifies_the_team(self):
        """Catches a regression where second card disqualifies the team no longer holds."""
        one = score(self.s, log(crates(2), crates(1), red_penalties=(penalty("pen.card", robot=1),)))
        self.assertEqual(one.alliances[RED].team_ranking_points[1], RankingPoints(0))  # lost the match: 0 RP anyway
        two = score(self.s, log(crates(1), crates(3), red_penalties=(penalty("pen.card", 2, robot=1),)))
        self.assertEqual(two.alliances[RED].team_ranking_points[1], RankingPoints(0))   # disqualified
        self.assertEqual(two.alliances[RED].team_ranking_points[2], RankingPoints(2))   # its partners keep the win
        self.assertTrue(any("addsup.team-cards" in n for n in two.alliances[RED].notes))
        control = score(self.s, log(crates(1), crates(3), red_penalties=(penalty("pen.card", robot=1),
                                                                         penalty("pen.card", robot=2))))
        self.assertEqual(control.alliances[RED].team_ranking_points[1], RankingPoints(2))  # one card each: no DQ

    def test_cards_from_two_rules_add_up_as_two_lines(self):
        """Catches a regression where cards from two rules add up as two lines no longer holds."""
        r = score(self.s, log([], crates(3), red_penalties=(penalty("pen.card", robot=3), penalty("pen.card", robot=3))))
        self.assertEqual(r.alliances[RED].team_ranking_points[3], RankingPoints(0))

    def test_playoff_alliance_cards(self):
        """Catches a regression where playoff alliance cards no longer holds."""
        two_teams = (penalty("pen.card", robot=1), penalty("pen.card", robot=2))
        r = score(self.s, log(crates(1), crates(5), red_penalties=two_teams, level=PLAYOFF))
        self.assertEqual(r.alliances[RED].match_points, Points(0))
        self.assertIs(r.alliances[RED].result, Result.LOSS)
        self.assertIs(r.alliances[BLUE].result, Result.WIN)
        q = score(self.s, log(crates(1), crates(5), red_penalties=two_teams))  # control: in qualification, per team
        self.assertEqual(q.alliances[RED].match_points, Points(15))
        self.assertIs(q.alliances[RED].result, Result.WIN)

    def test_both_disqualified_in_a_playoff(self):
        """Catches a regression where both disqualified in a playoff no longer holds."""
        red = (penalty("pen.dq-card", robot=1),)
        blue = (penalty("pen.dq-card", robot=2),)
        with self.assertRaisesRegex(LogError, "first_disqualified"):
            score(self.s, log(crates(2), crates(5), red_penalties=red, blue_penalties=blue, level=PLAYOFF))
        both = log(crates(2), crates(5), red_penalties=red, blue_penalties=blue, level=PLAYOFF)
        named = MatchLog(level=PLAYOFF, alliances=both.alliances, events=both.events, first_disqualified=BLUE)
        r = score(self.s, named)
        self.assertIs(r.alliances[BLUE].result, Result.LOSS)
        self.assertEqual(r.alliances[RED].match_points, Points(15))
        self.assertIs(r.alliances[RED].result, Result.WIN)

    def test_a_team_card_needs_its_robot(self):
        """Catches a regression where a team card needs its robot no longer holds."""
        with self.assertRaisesRegex(LogError, "robot whose team"):
            score(self.s, log([], [], red_penalties=(penalty("pen.card"),)))

    def test_cost_shows_how_cards_add_up(self):
        """Catches a regression where cost shows how cards add up no longer holds."""
        row = self.s.get("req.no-field-damage")
        card = Sanction(penalty=self.s.get("pen.card"), times=Times.ONCE, whom=Whom.VIOLATING_ROBOT)
        from .helpers import swap
        s = swap(self.s, row.id, consequences=(Tier(when=(), applies_if=(), stated="", combine=Combine.REPLACE,
                                                    effects=(card,)),))
        plain = "\n".join(cost(s, s.get(row.id)).lines)
        self.assertIn("if the team already received 1 x pen.card", plain)
        after = "\n".join(cost(s, s.get(row.id), earlier={"pen.card": 1}).lines)
        self.assertIn("given as pen.dq-card", after)
        self.assertNotIn("pen.dq-card", "\n".join(cost(self.s, row).lines))  # control: no card, no line

    def test_adds_up_refuses_nonsense(self):
        """Catches a regression where adds up refuses nonsense no longer holds."""
        card, dq = example().get("pen.card"), example().get("pen.dq-card")
        src = example().get("src.x144")
        ok = dict(id="addsup.x", label="x", sources=(src,), penalty=card, count=Count(2), becomes=dq,
                  per=Per.EACH_TEAM, levels=(MatchLevel.QUALIFICATION,))
        AddsUp(**ok)  # control
        for bad in ({"count": Count(1)}, {"becomes": card}, {"per": Per.EACH_ROBOT}, {"levels": ()}):
            with self.assertRaises(FieldError):
                AddsUp(**(ok | bad))


class EachEntry(unittest.TestCase):
    def setUp(self):
        self.s = without_gaps()

    def shelves(self, *counts, early=False):
        lines = [happened(f"ach.crate-on-shelf-{k}", "period.main", n) for k, n in enumerate(counts, 1) if n]
        if early:
            lines.append(happened("ach.early-start", None))
        return lines

    def test_each_shelf_must_reach_the_number(self):
        """Catches a regression where each shelf must reach the number no longer holds."""
        def stocked(*counts, early=False):
            return "ach.stocked-bin" in score(self.s, log(self.shelves(*counts, early=early), [])).alliances[BLUE].reached
        self.assertTrue(stocked(4, 4, 4))
        self.assertFalse(stocked(4, 4, 3))
        self.assertFalse(stocked(12, 0, 0))  # control: the entries are not added together
        self.assertTrue(stocked(4, 5, 0, early=True))
        self.assertFalse(stocked(4, 3, 3, early=True))

    def test_each_occurs_once_per_entry(self):
        """Catches a regression where each occurs once per entry no longer holds."""
        from game_model.score import _Scorer
        sc = _Scorer(self.s, log(self.shelves(4, 9, 2), []))
        self.assertEqual(sc.times(BLUE, self.s.get("ach.shelf-full")), 2)

    def test_each_needs_two_entries(self):
        """Catches a regression where each needs two entries no longer holds."""
        one = (self.s.get("ach.crate-on-shelf-1"),)
        CountAtLeast(counts=one, at_least=Count(4), whose=Whose.OWN)  # control
        with self.assertRaises(FieldError):
            CountAtLeast(counts=one, at_least=Count(4), whose=Whose.OWN, each=True)


class Loading(unittest.TestCase):
    def test_instate_of_an_element_state_holding_a_copy_loads(self):
        """Catches a regression where instate of an element state holding a copy loads no longer holds."""
        s = example()
        crate, perch, robot, src = s.get("piece.crate"), s.get("thing.perch"), s.get("thing.robot"), s.get("src.x142")
        loaded = Achievement(id="ach.perch-holds-crate", label="perch holding a crate", sources=(src,),
                             actor=Actor.ELEMENT, test=Observed(nature=Nature.STATE, judged_by=Judge.OFFICIALS,
                                                                involves=(perch, Copy(of=crate, side=Side.ANY))))
        state = InState(robot=Tested.ACTOR, state=Copy(of=loaded, side=Side.OWN), holds=True)
        Achievement(id="ach.perch-lit", label="perch lit", sources=(src,), actor=Actor.ELEMENT,  # crashed before
                    test=Observed(nature=Nature.STATE, judged_by=Judge.OFFICIALS, involves=(perch,), conditions=(state,)))
        on = Touches(robot=Tested.ACTOR, part=robot, things=(Copy(of=perch, side=Side.OWN),), excludes=(), via=(),
                     within=(), touching=True)
        with self.assertRaisesRegex(FieldError, "Touches.things instead"):  # control: still one way
            Achievement(id="ach.on-loaded-perch", label="x", sources=(src,), actor=Actor.ROBOT,
                        test=Observed(nature=Nature.STATE, judged_by=Judge.OFFICIALS, involves=(), conditions=(on, state)))


class CostHints(unittest.TestCase):
    def test_a_timed_tier_says_it_needs_at(self):
        """Catches a regression where a timed tier says it needs at no longer holds."""
        s = example()
        row = s.get("limit.mass")
        lines = "\n".join(cost(s, row).lines)
        self.assertIn("give --at", lines)
        with_at = "\n".join(cost(s, row, at=(Stage.MATCH_START,)).lines)
        self.assertNotIn("give --at", with_at)  # control


if __name__ == "__main__":
    unittest.main()
