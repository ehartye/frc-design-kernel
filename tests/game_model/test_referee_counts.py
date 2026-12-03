"""Criterion 14, calls and counts: an officials' call the engine asserts credits, marked as resting on an officials'
call, and without one the achievement is undecided and listed; counts over distinct copies of a place, over runs of
adjacent copies, and over robots on one copy of a group, as the seasons type them (a Measured COUNT per a Thing, with
Groups). On the invented season (referee_yard.py) with more invented rows. Each test names the failure it catches and
has a control."""

import unittest

from game_model import (Achievement, Actor, Basis, Belonging, Blank, Count, Edges, Groups, Judge, Measure, Measured,
                        Nature, Observed, Per, Season, Support, Tested, Thing, ThingKind, Touches, Unbounded)
from game_model.referee import Referee, RefereeInputError
from tests.game_model import referee_yard as yard
from tests.game_model import test_referee_fixes as fixes

S = yard.S


def _element(ident: str, of: Thing) -> Achievement:
    """A field element's state officials judge, with no typed condition (an officials' call per copy)."""
    return Achievement(id=ident, label=ident.split(".")[1], sources=S, actor=Actor.ELEMENT, test=Observed(
        nature=Nature.STATE, judged_by=Judge.OFFICIALS, involves=(of,)))


def _per_copy(ident: str, subject: Achievement, holder: Thing, least: int, groups: Groups = Groups.WHOLE):
    """An alliance state counted per copy of a Thing (`explain Measured`, per (EACH_ALLIANCE, the Thing))."""
    return Achievement(id=ident, label=ident.split(".")[1], sources=S, actor=Actor.ALLIANCE, test=Observed(
        nature=Nature.STATE, judged_by=Judge.OFFICIALS, conditions=(Measured(
            subject=subject, measure=Measure.COUNT, basis=Basis.MEASURED, per=(Per.EACH_ALLIANCE, holder),
            least=Count(least), most=Unbounded.UNBOUNDED, edges=Edges.ALLOWED, groups=groups),)))


# an alliance count officials call (orbs resting in the net), and a robot state inspectors judge
NET = fixes._thing("thing.net")
IN_NET = Achievement(id="ach.orbs-in-net", label="orbs in net", sources=S, actor=Actor.ALLIANCE, test=Observed(
    nature=Nature.STATE, judged_by=Judge.OFFICIALS, involves=(yard.ORB, yard.own(NET))))
INSPECTED = Achievement(id="ach.inspected", label="inspected", sources=S, actor=Actor.ROBOT, test=Observed(
    nature=Nature.STATE, judged_by=Judge.INSPECTORS))
# a rack of 5 slots in a row (runs of 3 adjacent filled slots), and 4 pegs (each holding a ring, once each)
RACK = fixes._thing("thing.rack")
SLOT = Thing(id="thing.slot", label="slot", sources=S, kind=ThingKind.FIXED_STRUCTURE, belongs=Belonging.EACH_ALLIANCE,
             copies=Count(5), part_of=(RACK,))
SLOT_FILLED = _element("ach.slot-filled", SLOT)
RUN = _per_copy("ach.run", SLOT_FILLED, RACK, 3, Groups.RUNS)
PEG = Thing(id="thing.peg", label="peg", sources=S, kind=ThingKind.FIXED_STRUCTURE, belongs=Belonging.EACH_ALLIANCE,
            copies=Count(4), part_of=(yard.FIELD,))
PEG_HELD = _element("ach.peg-holding-ring", PEG)
RINGED = _per_copy("ach.ringed-peg", PEG_HELD, PEG, 1)
# two bars, a group; two robots of an alliance held up by one bar
BAR_A, BAR_B = fixes._thing("thing.bar-a"), fixes._thing("thing.bar-b")
BARS = Thing(id="thing.bars", label="bars", sources=S, kind=ThingKind.GROUPING, belongs=Belonging.EACH_ALLIANCE,
             copies=Blank.NOT_APPLICABLE, part_of=(), members=(BAR_A, BAR_B))
ON_BAR = fixes._state("ach.on-bar", Actor.ROBOT, Touches(robot=Tested.ACTOR, part=yard.ROBOT, things=(yard.own(BARS),),
                                                         excludes=(), via=(), within=(), touching=True,
                                                         support=Support.SOME))
PAIRED = _per_copy("ach.paired-on-bar", ON_BAR, BARS, 2)
ROWS = [NET, IN_NET, INSPECTED, RACK, SLOT, SLOT_FILLED, RUN, PEG, PEG_HELD, RINGED, BAR_A, BAR_B, BARS, ON_BAR, PAIRED,
        *(yard._checked(f"award.{a.id[4:]}", a, 2) for a in (IN_NET, RUN, RINGED, PAIRED))]
_REF: list = []


def referee() -> Referee:
    if not _REF:
        _REF.append(Referee(Season(yard.ROWS + fixes.MORE + ROWS), yard.geometry()))
    return _REF[0]


def reading(snaps: list) -> dict:
    return referee().run(snaps)["readings"][0]


def credited(r: dict, achievement: str) -> list:
    return [(c["alliance"], c["count"], c["asserted"], c["officials_call"]) for c in r["credits"]
            if c["achievement"] == achievement]


def calls(*states: dict, robots: dict | None = None) -> list:
    """A match whose officials' calls (and any robots) are asserted at 50 s, checked at 60 s."""
    return [yard.full(0.0, robots), {"t": 50.0, "states": list(states)}, {"t": 60.0}]


class OfficialsCalls(unittest.TestCase):
    def test_an_asserted_call_credits_marked_as_a_call(self):
        """Catches an officials' call refused, credited unmarked, or credited without one: three orbs in blue's net,
        called, credit 3 occurrences marked asserted and an officials' call. Control: uncalled, nothing is credited
        and the state is listed as undecided; and the field system's leader is asserted but not a call."""
        r = reading(calls({"state": "ach.orbs-in-net", "holder": "BLUE", "count": 3}))
        self.assertEqual(credited(r, "ach.orbs-in-net"), [("BLUE", 3, True, True)])
        log = {(h["achievement"], h["count"]) for a in r["log"]["alliances"] for h in a["happened"]}
        self.assertIn(("ach.orbs-in-net", 3), log)
        control = reading(calls())
        self.assertEqual(credited(control, "ach.orbs-in-net"), [])
        self.assertIn(("ach.orbs-in-net", "BLUE", "definition"),
                      {(u["test"], u["holder"], u["fact"]) for u in control["undecided"]})
        fixes_r = fixes.result_of([yard.full(0.0), {"t": 10.0, "states": [{"state": "ach.leader", "holder": "BLUE"}]},
                                   fixes.orb_at(20.0, "thing.bell-mouth blue 1", "o1"), {"t": 60.0}])
        self.assertEqual([(c["asserted"], c["officials_call"]) for c in fixes_r["credits"]
                          if c["achievement"] == "ach.led-orb"], [(True, False)])  # control: not a call

    def test_a_state_inspectors_judge_is_still_refused(self):
        """Catches the asserted tier opened beyond the field system and officials: a state inspectors judge is
        refused. Control: an officials' call is taken."""
        with self.assertRaisesRegex(RefereeInputError, "INSPECTORS"):
            referee().begin().step(yard.full(0.0) | {"states": [{"state": "ach.inspected", "holder": "B1"}]})
        ok = referee().begin().step(yard.full(0.0) | {"states": [{"state": "ach.orbs-in-net", "holder": "RED"}]})
        self.assertEqual(ok["t"], 0.0)  # control


def filled(state: str, thing: str, *copies: int) -> list:
    return [{"state": state, "holder": f"{thing} blue {n}"} for n in copies]


class Runs(unittest.TestCase):
    def test_three_adjacent_filled_slots_make_one_run_and_a_gap_none(self):
        """Catches a run counted from how many slots are filled rather than which: slots 1, 2 and 3 make one run, and
        the log lists the slots. Control: slots 1, 2 and 4 make none; all five make one (a slot counts once)."""
        r = reading(calls(*filled("ach.slot-filled", "thing.slot", 1, 2, 3)))
        self.assertEqual(credited(r, "ach.run"), [("BLUE", 1, True, True)])
        lines = [h for a in r["log"]["alliances"] for h in a["happened"] if h["achievement"] == "ach.run"]
        self.assertEqual([(h["count"], h["copies"]) for h in lines], [(1, [1, 2, 3])])
        self.assertIn("award.run", {x["row"] for x in r["score"]["alliances"]["BLUE"]["lines"]})
        self.assertEqual(credited(reading(calls(*filled("ach.slot-filled", "thing.slot", 1, 2, 4))), "ach.run"), [])
        self.assertEqual(credited(reading(calls(*filled("ach.slot-filled", "thing.slot", 1, 2, 3, 4, 5))), "ach.run"),
                         [("BLUE", 1, True, True)])  # control


class DistinctCopies(unittest.TestCase):
    def test_each_copy_is_counted_once(self):
        """Catches copies counted by assertions rather than by copy: pegs 2 and 4 holding rings credit two, though
        peg 2 is called twice. Control: one peg credits one."""
        twice = calls(*filled("ach.peg-holding-ring", "thing.peg", 2, 4, 2))
        self.assertEqual(credited(reading(twice), "ach.ringed-peg"), [("BLUE", 2, True, True)])
        self.assertEqual(credited(reading(calls(*filled("ach.peg-holding-ring", "thing.peg", 3))), "ach.ringed-peg"),
                         [("BLUE", 1, True, True)])  # control

    def test_robots_on_one_copy_of_a_group(self):
        """Catches robots counted across the group's copies as if on one: B1 and B2 both held up by blue's bar A make
        one pair. Control: one on bar A and one on bar B make none."""
        def on(bar: str) -> list:
            return [{"other": f"thing.{bar} blue 1", "kind": "SUPPORT"}]
        same = reading(calls(robots={"B1": yard.robot("B1", touches=on("bar-a")),
                                     "B2": yard.robot("B2", touches=on("bar-a"))}))
        self.assertEqual(credited(same, "ach.paired-on-bar"), [("BLUE", 1, True, False)])
        apart = reading(calls(robots={"B1": yard.robot("B1", touches=on("bar-a")),
                                      "B2": yard.robot("B2", touches=on("bar-b"))}))
        self.assertEqual(credited(apart, "ach.paired-on-bar"), [])  # control


if __name__ == "__main__":
    unittest.main()
