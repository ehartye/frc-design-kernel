"""The referee checks one declared occupied slot on the native match clock."""

import unittest

from game_model import Alliance
from game_model.referee import Referee, RefereeInputError

from . import referee_yard as yard
from .test_referee import reading


def opening(name="R2", facts=None):
    return {"t": 0, "robots": {name: yard.robot("B2") if facts is None else facts},
            "pieces": {"o1": yard.orb()}}


class Rehearsal(unittest.TestCase):
    def setUp(self):
        self.referee = Referee(yard.season(), yard.geometry())

    def test_slot_is_bound_to_the_opened_body_and_replays(self):
        """Catches inferring a slot from an engine ID or getting a different result from replay."""
        frames = [opening(), {"t": 1, "events": [yard.orb_event(1, by="R2")]}]
        match = self.referee.begin_rehearsal("BLUE", 2)
        self.assertEqual(match.observation_schedule(), self.referee.begin().observation_schedule())
        for frame in frames:
            match.step(frame)
        report = match.end()
        self.assertEqual(report["rehearsal"],
                         {"alliance": "BLUE", "slot": 2, "robot": "R2", "full_match_robot_count": 4})
        self.assertEqual(reading(report)["score"]["alliances"]["BLUE"]["match_points"]["si"], 1)
        self.assertEqual(report, self.referee.run_rehearsal(frames, Alliance.BLUE, 2))
        full = Referee(yard.season(), yard.geometry(), running=False)
        self.assertEqual(report, full.run_rehearsal(frames, "BLUE", 2))

    def test_opening_requires_one_body_in_the_declared_slot(self):
        """Catches a wrong or extra robot passing a count-only opening check."""
        match = self.referee.begin_rehearsal("BLUE", 2)
        wrong = [opening("B1", yard.robot("B1")), opening("R2", yard.robot("R2")), yard.full(0), {"t": 0}]
        for frame in wrong:
            with self.subTest(frame=frame), self.assertRaisesRegex(RefereeInputError, "rehearsal"):
                match.step(frame)
            self.assertIsNone(match.world.t)
        match.step(opening())

    def test_bound_body_keeps_its_identity_and_slot(self):
        """Catches replacing an opened robot with another ID or changing its alliance or slot."""
        match = self.referee.begin_rehearsal("BLUE", 2)
        match.step(opening())
        for robots in ({"B2": yard.robot("B2")}, {"R2": yard.robot("B1")}, {"R2": yard.robot("R2")}):
            with self.subTest(robots=robots), self.assertRaisesRegex(RefereeInputError, "snapshot.robots"):
                match.step({"t": 1, "robots": robots})
            self.assertEqual(match.world.t, 0)
        match.step({"t": 1, "robots": {"R2": yard.robot("B2", x=1, y=3.2)}})
        self.assertEqual(match.end()["rehearsal"]["robot"], "R2")

    def test_selection_requires_a_native_alliance_and_slot(self):
        """Catches a selection with an invalid alliance or a non-native slot number."""
        for alliance, slot in (("blue", 2), ("GREEN", 2), (None, 2), ("BLUE", 0), ("RED", 3),
                               ("BLUE", True), ("BLUE", 1.0)):
            with self.subTest(alliance=alliance, slot=slot), self.assertRaisesRegex(RefereeInputError, "rehearsal"):
                self.referee.begin_rehearsal(alliance, slot)

    def test_official_path_still_requires_the_full_roster(self):
        """Catches a reduced rehearsal becoming accepted by the official entry points."""
        with self.assertRaisesRegex(RefereeInputError, "every robot"):
            self.referee.run([opening()])
        self.assertIn("error", self.referee.run_matches([{"snapshots": [opening()]}])[0])
        self.assertNotIn("rehearsal", self.referee.run([yard.full(0)]))
