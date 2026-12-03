"""Asserted states (`explain StateFact`) are only the field system's, and keep the season's timing: a state the season
decides once at a moment takes effect at that moment and is decided once; a state that holds only in some periods
holds only there. On the invented season (referee_yard.py, test_referee_fixes.py) with a few more rows. Each test
names the failure it catches and has a control."""

import unittest
from dataclasses import replace

from game_model import Achievement, Actor, InState, Judge, Nature, Observed, Season, Tested
from game_model.referee import Referee, RefereeInputError
from tests.game_model import referee_yard as yard
from tests.game_model import test_referee_fixes as fixes

S = yard.S
FLAGGED = Achievement(id="ach.flagged", label="flagged", sources=S, actor=Actor.ROBOT, test=Observed(
    nature=Nature.STATE, judged_by=Judge.OFFICIALS))
"""A robot state officials judge, with no typed condition."""
GATE_OPEN = Achievement(id="ach.gate-open", label="gate open", sources=S, actor=Actor.ALLIANCE, test=Observed(
    nature=Nature.STATE, judged_by=Judge.FIELD_SYSTEM, when=(fixes.W2,)))
"""An alliance state the field system decides, only in window 2 (20-30 s)."""
LED_EARLY = yard._sensed("award.led-orb-opening", fixes.LED_ORB, 2, yard.OPENING)
_REF: list = []


def referee() -> Referee:
    if not _REF:
        _REF.append(Referee(Season(yard.ROWS + fixes.MORE + [FLAGGED, GATE_OPEN, LED_EARLY]), yard.geometry()))
    return _REF[0]


def reading(snaps: list) -> dict:
    return referee().run(snaps)["readings"][0]


def asserting(t: float, *states: dict) -> dict:
    return {"t": t, "states": list(states)}


LEADS = {"state": "ach.leader", "holder": "BLUE", "holds": True}


class FieldSystemOrOfficials(unittest.TestCase):
    def test_a_state_officials_judge_is_taken_as_their_call(self):
        """Catches an officials-judged state refused or taken as the field system's (the owner's WP1c decision: the
        engine stands in for the officials, and says so): a robot flagged is held, its timeline begins. Control: the
        field system's leader is taken too; a state inspectors judge is refused (test_referee_counts)."""
        first = yard.full(0.0)
        first["states"] = [{"state": "ach.flagged", "holder": "B1"}]
        match = referee().begin()
        self.assertIn({"state": "ach.flagged", "holder": "B1", "change": "BEGIN", "at": 0.0},
                      match.step(first)["readings"][0]["changes"])
        first["states"] = [LEADS]
        self.assertEqual(referee().begin().step(first)["t"], 0.0)  # control


class TheSeasonsTiming(unittest.TestCase):
    def test_a_dated_negative_call_does_not_resolve_an_earlier_event(self):
        """Catches using a newly called or inferred false answer for an event from before the call."""
        event = replace(fixes.LED_ORB, id="ach.unled-orb", test=replace(fixes.LED_ORB.test, conditions=(
            InState(robot=Tested.ACTOR, state=fixes.LEADER, holds=False),)))
        ref = Referee(Season(yard.ROWS + fixes.MORE + [event]), yard.geometry())
        times = ((8, "early"), (10, "boundary"), (12, "late"))
        events = [yard.orb_event(t, "thing.bell-mouth blue 1", part) for t, part in times]
        tick = {"t": 12, "pieces": {p: yard.orb(5) for _, p in times}, "events": events}
        for call in (dict(LEADS, at=10, holds=False), dict(LEADS, at=10, holder="RED")):
            with self.subTest(call=call):
                answer = ref.run([yard.full(0), tick | {"states": [call]}, {"t": 60}])["readings"][0]
                self.assertEqual([e["credited"] for e in answer["events"]], [[], [event.id], [event.id]])

    def test_a_windowed_assertion_is_looked_up_at_the_event_time(self):
        """Catches an already declared state beginning at the reporting tick or missed if its window has closed."""
        condition = InState(robot=Tested.ACTOR, state=GATE_OPEN, holds=True)
        event = replace(fixes.LED_ORB, test=replace(fixes.LED_ORB.test, conditions=(condition,)))
        ref = Referee(Season([*yard.ROWS, fixes.BELL, fixes.BELL_MOUTH, fixes.W2, GATE_OPEN, event]), yard.geometry())
        start = yard.full(0) | {"states": [{"state": GATE_OPEN.id, "holder": "BLUE"}]}
        times = ((19, "early"), (20, "start"), (21, "inside"), (25, "middle"))
        events = [yard.orb_event(t, "thing.bell-mouth blue 1", name) for t, name in times]
        tick = {"pieces": {name: yard.orb(5) for _, name in times}, "events": events}
        expected = [[], [event.id], [event.id], [event.id]]
        for snapshots in ([{"t": 25} | tick], [{"t": 31} | tick],
                          [fixes.orb_at(t, "thing.bell-mouth blue 1", name) for t, name in times]):
            answer = ref.run([start, *snapshots, {"t": 60}])["readings"][0]
            self.assertEqual([e["credited"] for e in answer["events"]], expected)
            if snapshots[0]["t"] <= 25:
                gate = [s for s in answer["timeline"] if s["state"] == GATE_OPEN.id]
                self.assertEqual([(s["change"], s["at"]) for s in gate], [("BEGIN", 20), ("END", 30)])

    def test_batched_events_read_the_state_at_their_individual_times(self):
        """Catches a scheduled or dated assertion paying an event from before it took effect within a snapshot."""
        a, b, c = (yard.orb_event(t, "thing.bell-mouth blue 1", p) for t, p in ((8, "early"), (11, "later"), (12, "last")))
        tick = {"t": 12, "pieces": {p: yard.orb(5.0) for p in ("early", "later", "last")}, "events": [a, b, c]}
        first = yard.full(0.0)
        for opening, later in (([LEADS], []), ([], [dict(LEADS, at=10)])):
            result = reading([first | {"states": opening}, tick | {"states": later}, {"t": 60}])
            self.assertEqual([e["credited"] for e in result["events"]], [[], ["ach.led-orb"], ["ach.led-orb"]])

    def test_a_state_decided_at_a_moment_takes_effect_then(self):
        """Catches an asserted state that holds before the moment the season decides it: the leader (decided at 10 s)
        asserted at 0 s begins at 10 s, so an orb at 5 s in Opening earns nothing and one at 20 s earns. Control: the
        20 s orb is credited, so the assertion was held."""
        snaps = [yard.full(0.0) | {"states": [LEADS]}, fixes.orb_at(5.0, "thing.bell-mouth blue 1", "o1"),
                 fixes.orb_at(20.0, "thing.bell-mouth blue 1", "o2"), {"t": 60.0}]
        r = reading(snaps)
        paid = {e["at"]: e["credited"] for e in r["events"]}
        self.assertEqual(paid[5.0], [])
        self.assertEqual(paid[20.0], ["ach.led-orb"])  # control
        self.assertEqual([(x["change"], x["at"]) for x in r["timeline"] if x["state"] == "ach.leader"],
                         [("BEGIN", 10.0)])

    def test_a_state_decided_once_is_not_decided_again(self):
        """Catches a state the season decides once being changed later: asserting the leader false at 30 s, after it
        was decided true, is refused. Control: asserting the same value again is taken."""
        match = referee().begin()
        match.step(yard.full(0.0) | {"states": [LEADS]})
        match.step(asserting(20.0, LEADS))  # control: the same decision again
        with self.assertRaisesRegex(RefereeInputError, "decided once"):
            match.step(asserting(30.0, {**LEADS, "holds": False}))

    def test_a_state_held_only_in_some_periods_holds_only_there(self):
        """Catches an asserted state that holds outside its `when`: the gate asserted open from 0 s begins at 20 s
        (window 2) and ends at 30 s. Control: inside the window it holds (the timeline begins it)."""
        snaps = [yard.full(0.0) | {"states": [{"state": "ach.gate-open", "holder": "RED"}]}] + [
            {"t": float(t)} for t in (10, 20, 25, 30, 40)]
        changes = [(x["change"], x["at"]) for x in reading(snaps)["timeline"] if x["state"] == "ach.gate-open"]
        self.assertEqual(changes, [("BEGIN", 20.0), ("END", 30.0)])


if __name__ == "__main__":
    unittest.main()
