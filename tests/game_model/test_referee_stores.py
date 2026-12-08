"""Typed Store capacity and stock are enforced in chronological event order."""

import unittest

from game_model import Achievement, Actor, Belonging, Count, Judge, Nature, Observed, Season, Store, Thing, ThingKind, Use
from game_model.referee import Referee

from . import referee_yard as yard
from .test_referee import reading

BANK_BTN = Thing(id="thing.bank-btn", label="bank spend button", sources=yard.S, kind=ThingKind.FIELD,
                 belongs=Belonging.EACH_ALLIANCE, copies=Count(1), part_of=(yard.GOAL,))
FILL = Achievement(id="ach.store-fill", label="fill bank", sources=yard.S, actor=Actor.ALLIANCE,
                   test=Observed(nature=Nature.EVENT, judged_by=Judge.FIELD_SYSTEM, involves=(yard.ORB, yard.own(yard.MOUTH))))
SPEND_ONE = Achievement(id="ach.store-spend-one", label="spend one", sources=yard.S, actor=Actor.ALLIANCE,
                        test=Observed(nature=Nature.EVENT, judged_by=Judge.FIELD_SYSTEM, involves=(yard.own(BANK_BTN),)))
BANK = Store(id="store.yard-bank", label="yard bank", sources=yard.S, holder=Actor.ALLIANCE,
             fills=(FILL,), most=Count(2), used_by=(Use(achievement=SPEND_ONE, count=Count(1)),))


class StoreChronologyTests(unittest.TestCase):
    def _ref(self):
        season = Season([*yard.ROWS, BANK_BTN, FILL, SPEND_ONE, BANK])
        return Referee(season, yard.geometry())

    def test_fill_at_capacity_and_use_without_stock_are_not_credited(self):
        """Catches fills credited above Store.most or uses credited before sufficient fills arrive."""
        ref = self._ref()
        mouth_key = f"{yard.MOUTH.id} blue 1"
        snaps = [
            yard.full(0.0, pieces={"a": yard.orb(), "b": yard.orb(), "c": yard.orb(), "d": yard.orb()}),
            # Spend at empty store -> refused
            {"t": 5.0, "events": [{"key": "thing.bank-btn blue 1", "at": 5.0}]},
            # Three fills in one snapshot -> first two fill to capacity 2, third is dropped
            {"t": 10.0, "events": [
                {"key": mouth_key, "piece": "a", "at": 9.7},
                {"key": mouth_key, "piece": "b", "at": 9.8},
                {"key": mouth_key, "piece": "c", "at": 9.9},
            ]},
            # Spend one (stock 2 -> 1), then refill (1 -> 2), then overflow again (dropped)
            {"t": 15.0, "events": [
                {"key": "thing.bank-btn blue 1", "at": 14.5},
                {"key": mouth_key, "piece": "d", "at": 14.8},
                {"key": mouth_key, "piece": "a", "at": 14.9},
            ]},
            {"t": 60.0},
        ]
        res = reading(ref.run(snaps))
        by_at = {ev["at"]: ev["credited"] for ev in res["events"]}
        self.assertNotIn(SPEND_ONE.id, by_at[5.0])
        self.assertIn(FILL.id, by_at[9.7])
        self.assertIn(FILL.id, by_at[9.8])
        self.assertNotIn(FILL.id, by_at[9.9])
        self.assertIn(SPEND_ONE.id, by_at[14.5])
        self.assertIn(FILL.id, by_at[14.8])
        self.assertNotIn(FILL.id, by_at[14.9])
        self.assertEqual(sum(c["count"] for c in res["credits"] if c["alliance"] == "BLUE" and c["achievement"] == FILL.id), 3)
        self.assertEqual(sum(c["count"] for c in res["credits"] if c["alliance"] == "BLUE" and c["achievement"] == SPEND_ONE.id), 1)
        self.assertNotIn("error", res["score"])
