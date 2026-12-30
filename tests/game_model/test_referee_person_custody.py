"""Use two distinct people and a neutral fixture to check custody limits."""

import unittest
from dataclasses import replace

from game_model import Actor, Belonging, Blank, Count, Handling, InPersonCustody, Judge, Measure, Nature, Observed, Season, Thing, ThingKind
from game_model.referee import Referee, RefereeInputError
from tests.game_model import referee_yard as yard

LOADER = Thing(id="thing.loader", label="loader", sources=yard.S, kind=ThingKind.PERSON,
               belongs=Belonging.EACH_TEAM, copies=Blank.NOT_APPLICABLE, part_of=())
ROSTER = {
    "BL1": {"role": LOADER.id, "alliance": "BLUE", "team_slot": 1},
    "BL2": {"role": LOADER.id, "alliance": "BLUE", "team_slot": 1},
    "RL": {"role": LOADER.id, "alliance": "RED", "team_slot": 1},
}


def custody_state(mode):
    return yard.Achievement(id=f"ach.loader-{mode.name.lower().replace('_', '-')}", label=mode.name, sources=yard.S,
                            actor=Actor.PIECE, test=Observed(nature=Nature.STATE, judged_by=Judge.OFFICIALS,
                            involves=(yard.ORB,), person_custody=InPersonCustody(role=LOADER, mode=mode)))


HELD = custody_state(Handling.HELD)
TRANSFER = custody_state(Handling.IMMEDIATE_TRANSFER)
LIMIT = replace(yard.TALL, id="limit.loader-count", label="up to two orbs held per loader", subject=HELD,
                measure=Measure.COUNT, most=Count(2), per=(LOADER,), excludes=(TRANSFER,),
                consequences=(yard.Tier(when=(), applies_if=(), stated="", combine=yard.Combine.REPLACE, effects=(
                    yard.Sanction(penalty=yard.MINOR, times=yard.Times.ONCE, whom=yard.Whom.VIOLATING_ALLIANCE),)),))


def referee():
    return Referee(Season([*yard.ROWS, LOADER, HELD, TRANSFER, LIMIT]), yard.geometry())


def held(person, mode="HELD"):
    return {**yard.orb(), "person_custody": {"person": person, "mode": mode}}


class PersonCustody(unittest.TestCase):
    def test_per_person_limit_separates_split_custody_and_immediate_transfer(self):
        """Catches a regression where per person limit separates split custody and immediate transfer no longer holds."""
        counts = {"o1": held("BL1"), "o2": held("BL1"), "o3": held("BL2"), "o4": held("RL")}
        match = referee().begin()
        match.step({**yard.full(0, pieces={key: yard.orb() for key in counts}), "people": ROSTER})
        self.assertEqual(match.step({"t": 12, "pieces": counts})["readings"][0]["violations"], [])
        self.assertEqual(match.step({"t": 13, "pieces": {"o3": held("BL1", "IMMEDIATE_TRANSFER")}})["readings"][0]["violations"], [])
        violation, = match.step({"t": 14, "pieces": {"o3": held("BL1")}})["readings"][0]["violations"]
        self.assertEqual((violation["rule"], violation["person"], violation["robot"], violation["value"]),
                         (LIMIT.id, "BL1", None, 3))
        match.step({"t": 15, "pieces": {"o3": held("BL1", "IMMEDIATE_TRANSFER")}})
        reading, = match.end()["readings"]
        violation, = reading["violations"]
        self.assertEqual((violation["begin"], violation["end"]), (14, 15))
        blue, = [row for row in reading["log"]["alliances"] if row["alliance"] == "BLUE"]
        self.assertEqual(blue["penalties"], [{"penalty": yard.MINOR.id, "count": 1, "robot": None}])

    def test_rejects_invented_roster_identity_before_advancing(self):
        """Catches a regression where rejects invented roster identity before advancing no longer holds."""
        match = referee().begin()
        match.step({**yard.full(0, pieces={"o1": yard.orb()}), "people": ROSTER})
        with self.assertRaisesRegex(RefereeInputError, "not a registered person"):
            match.step({"t": 11, "pieces": {"o1": held("NOT_REGISTERED")}})
        with self.assertRaisesRegex(RefereeInputError, "robot actor"):
            event = {**yard.orb_event(11, by="B1"), "person": "BL1"}
            match.step({"t": 11, "events": [event]})
        with self.assertRaisesRegex(RefereeInputError, "opening snapshot"):
            match.step({"t": 11, "people": {}})
        with self.assertRaisesRegex(RefereeInputError, "cannot both be reported"):
            match.step({"t": 11, "pieces": {"o1": {**held("BL1"), "holder": "B1"}}})
        event = {**yard.orb_event(11), "person": "BL1"}
        self.assertEqual(match.step({"t": 11, "events": [event]})["t"], 11)
        seen, = match.end()["readings"][0]["events"]
        self.assertEqual((seen["person"], seen["piece"], seen["robot"]), ("BL1", "o1", None))
