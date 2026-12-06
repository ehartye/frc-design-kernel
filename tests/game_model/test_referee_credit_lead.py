"""Running credit decisions from the referee's invented field and awards."""

import unittest
from dataclasses import replace

from game_model import Instant, Season
from game_model.field import CountedUntil
from game_model.referee import Referee, RefereeInputError
from game_model.scoring import CreditLead
from tests.game_model import referee_yard as yard


class CreditLeader(unittest.TestCase):
    def setUp(self):
        self.lead = yard._alliance("ach.opening-lead", decided_at=Instant(10), one_alliance=True,
                                   credit_lead=CreditLead(achievement=yard.ORB_IN, period=yard.OPENING))
        self.referee = Referee(Season([*yard.ROWS, self.lead]), yard.geometry())

    def test_detector_time_controls_the_leader_for_a_batched_snapshot(self):
        """A late report keeps the event's credit time. A simultaneous detector event belongs to Main."""
        for detector, blue_count, leader, basis in ((9.9, 1, "BLUE", "CREDIT"),
                                                    (10.0, 0, "RED", "TIE_BREAK")):
            with self.subTest(detector=detector):
                match = self.referee.begin()
                match.step({**yard.full(0), "tie_breaks": {self.lead.id: "RED"}})
                tick = match.step(yard.full(10, pieces={"o1": yard.orb()}, events=[yard.orb_event(detector)]))
                decision, = tick["readings"][0]["credit_leads"]
                self.assertEqual((decision["at"], decision["counts"], decision["alliance"], decision["basis"]),
                                 (10, {"BLUE": blue_count, "RED": 0}, leader, basis))
                self.assertEqual(match.end()["readings"][0]["credit_leads"], [decision])

    def test_missing_draw_remains_unknown_and_late_draw_is_refused(self):
        """A tied match needs a timely field draw. Reject a late input before it advances the match."""
        match = self.referee.begin()
        match.step(yard.full(0))
        with self.assertRaisesRegex(RefereeInputError, "a tie break must arrive by the state's decision time"):
            match.step({**yard.full(11), "tie_breaks": {self.lead.id: "BLUE"}})
        tick = match.step(yard.full(10))
        decision, = tick["readings"][0]["credit_leads"]
        self.assertEqual((decision["alliance"], decision["basis"]), (None, "MISSING_TIE_BREAK"))

    def test_credit_windows_describe_only_the_scoring_family(self):
        """Award periods come from the authored event. Unrelated awards are absent."""
        match = self.referee.begin()
        windows = match.active_credit_windows(self.lead.id)["readings"][0]["windows"]
        self.assertEqual([(w["award"], w["alliance"], w["start"], w["end"], w["eligible"]) for w in windows],
                         [("award.orb-opening", side, 0, 10, True) for side in ("BLUE", "RED")]
                         + [("award.orb-main", side, 10, 60, True) for side in ("BLUE", "RED")])
        with self.assertRaisesRegex(RefereeInputError, "is not a credit-lead state"):
            match.active_credit_windows(yard.LIT.id)

    def test_forecast_checks_late_credit_without_advancing_the_match(self):
        """The clock can stop before a regular scoring event stops earning its award."""
        awards = {"award.orb-opening": CountedUntil(until=Instant(13)),
                  "award.orb-main": CountedUntil(until=Instant(63))}
        rows = [replace(row, assessed=awards[row.id]) if row.id in awards else row for row in yard.ROWS]
        match = Referee(Season([*rows, self.lead]), yard.geometry()).begin()
        match.step(yard.full(0))
        for at, eligible in ((9.9, True), (10., True), (60., True), (63., True), (63.01, False)):
            with self.subTest(at=at):
                report, = match.forecast_event_credit(self.lead.id, "BLUE", at)["readings"]
                self.assertIs(report["eligible"], eligible)
                self.assertEqual(match.world.t, 0.)
        with self.assertRaisesRegex(RefereeInputError, "forecast time"):
            match.forecast_event_credit(self.lead.id, "BLUE", float("nan"))
