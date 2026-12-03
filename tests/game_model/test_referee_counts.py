"""Criterion 14, calls and counts: an officials' call the engine asserts credits, marked as resting on an officials'
call, and without one the achievement is undecided and listed; counts over distinct copies of a place, over runs of
adjacent copies, and over robots on one copy of a group, as the seasons type them (a Measured COUNT per a Thing, with
Groups). On the invented season (referee_yard.py) with more invented rows. Each test names the failure it catches and
has a control."""

import unittest
from dataclasses import replace

from game_model import (Achievement, Actor, Award, Basis, Belonging, Blank, CheckedAt, Count, CountAtLeast, Edges,
                        Groups, InState, Instant, Judge, Measure, Measured, Nature, Observed, Per, RankingPoints, Season,
                        Support, Tested, Thing, ThingKind, Touches, Unbounded, Whose)
from game_model.referee import Referee, RefereeInputError
from game_model.vocab_select import CreditEvent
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

    def test_two_racks_with_identical_runs_have_separate_scoring_lines(self):
        """Catches identical copy numbers from distinct racks merged into one invalid scoring line."""
        other_rack = replace(RACK, id="thing.second-rack", label="second rack")
        other_slot = replace(SLOT, id="thing.second-slot", label="second slot", part_of=(other_rack,))
        racks = replace(BARS, id="thing.racks", label="racks", members=(RACK, other_rack))
        full = replace(SLOT_FILLED, test=replace(SLOT_FILLED.test, involves=(SLOT, other_slot)))
        run = _per_copy(RUN.id, full, racks, 3, Groups.RUNS)
        award = yard._checked("award.run", run, 2)
        season = Season([*yard.ROWS, RACK, SLOT, other_rack, other_slot, racks, full, run, award])
        only_first = filled(full.id, SLOT.id, 1, 2, 3)
        for running in (True, False):
            ref = Referee(season, yard.geometry(), running=running)
            for second, count in (((), 1), (filled(full.id, other_slot.id, 1, 2, 3), 2)):
                answer = ref.run(calls(*only_first, *second))["readings"][0]
                self.assertNotIn("error", answer["score"])
                self.assertEqual(credited(answer, run.id), [("BLUE", count, True, True)])
                self.assertEqual(answer["score"]["alliances"]["BLUE"]["match_points"]["si"], 2 * count)


class CountedPrerequisites(unittest.TestCase):
    def test_counts_of_called_robots_pieces_and_elements_keep_the_call(self):
        """Catches a qualifying count losing the authority of the officials who called its counted items."""
        robot = fixes._state("ach.checked-robot", Actor.ROBOT)
        piece = fixes._state("ach.checked-orb", Actor.PIECE, involves=(yard.ORB,))
        subjects = (robot, piece, PEG_HELD)
        awards, checks = [], []
        for subject in subjects:
            count = yard._count_of(subject)
            for least in (1, 2):
                ident = f"{subject.id[4:]}-{least}"
                checked = fixes._state(f"ach.count-{ident}", Actor.ALLIANCE, replace(count, least=Count(least)))
                awards.append(yard._checked(f"award.{ident}", checked, 2))
                checks.append((checked, least))
        season = Season([*yard.ROWS, PEG, *subjects, *(checked for checked, _ in checks), *awards])
        statements = [{"state": subject.id, "holder": holder}
                      for subject, holder in zip(subjects, ("B1", "orb", "thing.peg blue 2"), strict=True)]
        for running in (True, False):
            ref = Referee(season, yard.geometry(), running=running)
            answer = ref.run([yard.full(0, pieces={"orb": yard.orb()}),
                              {"t": 50, "states": statements}, {"t": 60}])["readings"][0]
            for checked, least in checks:
                expected = [("BLUE", 1, True, True)] if least == 1 else []
                if checked.id == "ach.count-checked-orb-1":  # the called orb is shared
                    expected.append(("RED", 1, True, True))
                self.assertEqual(credited(answer, checked.id), expected, checked.id)
            self.assertEqual(answer["score"]["alliances"]["BLUE"]["match_points"]["si"], 6)
            self.assertEqual(answer["score"]["alliances"]["RED"]["match_points"]["si"], 2)

    def test_an_event_preserves_the_call_on_its_involved_piece(self):
        """Catches losing a piece's call, applying it too early, or crediting a piece without one."""
        marked = fixes._state("ach.checked-orb", Actor.PIECE, involves=(yard.ORB,))
        event = replace(yard.ORB_IN, id="ach.checked-orb-in-goal",
                        test=replace(yard.ORB_IN.test, involves=(marked, yard.own(yard.GOAL))))
        award = yard._sensed("award.checked-orb", event, 2, yard.MAIN)
        ref = Referee(Season([*yard.ROWS, marked, event, award]), yard.geometry())
        events = [yard.orb_event(t, piece=piece) for t, piece in ((11, "called"), (12, "called"),
                                                               (13, "called"), (13, "other"))]
        call = {"state": marked.id, "holder": "called"}
        first = yard.full(0, pieces={p: yard.orb() for p in ("called", "other")})
        for initial, holds, expected in (([], True, [False, True, True, False]),
                                         ([call], False, [True, False, False, False])):
            answer = ref.run([first | {"states": initial},
                              {"t": 13, "states": [dict(call, at=12, holds=holds)], "events": events},
                              {"t": 60}])["readings"][0]
            self.assertEqual([event.id in entry["credited"] for entry in answer["events"]], expected)
            self.assertEqual(credited(answer, event.id), [("BLUE", sum(expected), True, True)])
            self.assertEqual(any(u["test"] == event.id and marked.id in u["missing"] for u in answer["undecided"]), holds)

    def test_a_false_touch_state_keeps_its_provenance_when_negated(self):
        """Catches a position-and-no-support credit dropping the asserted answer that ruled out support."""
        waiting = fixes._state("ach.waiting", Actor.ROBOT,
                                 InState(robot=Tested.ACTOR, state=yard.IN_YARD, holds=True),
                                 InState(robot=Tested.ACTOR, state=yard.ON_LEDGE, holds=False))
        award = yard._checked("award.waiting", waiting, 2)
        ref = Referee(Season([*yard.ROWS, waiting, award]), yard.geometry())
        for surface, expected in ((yard.FIELD.id + " none 1", [("BLUE", 1, True, False)]),
                                  (yard.LEDGE.id + " blue 1", [])):
            robot = yard.robot("B1", 2.4, -0.4, touches=[{"other": surface, "kind": "SUPPORT"}])
            result = ref.run(calls(robots={"B1": robot}))["readings"][0]
            self.assertEqual(credited(result, waiting.id), expected)

    def test_a_touch_of_an_officials_called_element_keeps_the_call(self):
        """Catches a credit supported by a called element state losing its officials' call flag."""
        contact = replace(yard.ON_LEDGE.test.conditions[0], things=(yard.own(PEG_HELD),))
        active = fixes._state("ach.on-checked-peg", Actor.ROBOT, contact)
        award = yard._checked("award.on-checked-peg", active, 2)
        ref = Referee(Season([*yard.ROWS, PEG, PEG_HELD, active, award]), yard.geometry())
        key = "thing.peg blue 2"
        robot = yard.robot("B1", touches=[{"other": key, "kind": "SUPPORT"}])
        for holder, expected in ((key, [("BLUE", 1, True, True)]), ("thing.peg blue 3", [])):
            result = ref.run(calls({"state": PEG_HELD.id, "holder": holder}, robots={"B1": robot}))["readings"][0]
            self.assertEqual(credited(result, active.id), expected)

    def test_a_held_count_keeps_the_first_period_for_each_scoring_position(self):
        """Catches later items in a continuing count all paid at its first period's higher rate."""
        aid = yard._checked("award.net-main", IN_NET, 2)
        main = replace(aid, credit_event=CreditEvent.REACHED)
        opening = replace(main, id="award.net-opening", during=(yard.OPENING,),
                          assessed=CheckedAt(at=Instant(60), reached_by=Instant(10)))
        ref = Referee(Season([*yard.ROWS, NET, IN_NET, opening, main]), yard.geometry())
        announced = lambda t, n: {"t": t, "states": [{"state": IN_NET.id, "holder": "BLUE", "count": n}]}
        for final, counts in ((2, {yard.OPENING.id: 1, yard.MAIN.id: 1}), (1, {yard.OPENING.id: 1})):
            answer = ref.run([yard.full(0.0), announced(3, 1), announced(30, 3),
                              announced(50, final), {"t": 60}])["readings"][0]
            self.assertEqual({period: count for _, period, count, _ in fixes.credits(answer, IN_NET.id)}, counts)

    def test_a_robot_condition_can_count_its_alliance_partners(self):
        """Catches a robot unable to use an alliance-wide count that includes its other robot."""
        needs_orb = fixes._state("ach.partner-orb", Actor.ROBOT, yard._count_of(yard.ON_LEDGE))
        award = yard._checked("award.partner-orb", needs_orb, 2)
        ref = Referee(Season([*yard.ROWS, needs_orb, award]), yard.geometry())
        ledge = {"other": yard.LEDGE.id + " blue 1", "kind": "SUPPORT"}
        on = ref.run(calls(robots={"B2": yard.robot("B2", touches=[ledge])}))["readings"][0]
        self.assertEqual(credited(on, needs_orb.id), [("BLUE", 1, True, False)] * 2)
        self.assertEqual(credited(ref.run(calls())["readings"][0], needs_orb.id), [])

    def test_called_prerequisite_reports_the_count_officials_called(self):
        """Catches a called count reduced to one occurrence in the scoring log when no award directly pays it."""
        meets = Achievement(id="ach.met-target", label="net target met", sources=S, actor=Actor.ALLIANCE,
                            test=CountAtLeast(counts=(IN_NET,), at_least=Count(3), whose=Whose.OWN))
        award = Award(id="award.met-target", label="net target", sources=S, achievement=meets, value=RankingPoints(1),
                      during=(), assessed=CheckedAt(at=Instant(60), reached_by=yard.NA), levels=yard.BOTH,
                      credit_event=Blank.NOT_APPLICABLE)
        ref = Referee(Season([*yard.ROWS, NET, IN_NET, meets, award]), yard.geometry())
        for count, expected in ((3, 1), (2, 0)):
            answer = ref.run(calls({"state": IN_NET.id, "holder": "BLUE", "count": count}))["readings"][0]
            self.assertEqual(answer["score"]["alliances"]["BLUE"]["ranking_points"]["si"], expected)

    def test_a_nested_prerequisite_keeps_its_field_element_state(self):
        """Catches a valid robot credit with a nested field state missing from the scorer's log."""
        gate = _element("ach.gate-open", yard.LEDGE)
        eligible = fixes._state("ach.eligible", Actor.ROBOT,
                                 InState(robot=Tested.ACTOR, state=yard.own(gate), holds=True))
        checked = fixes._state("ach.gate-bonus", Actor.ROBOT,
                                InState(robot=Tested.ACTOR, state=eligible, holds=True))
        award = yard._checked("award.gate-bonus", checked, 2)
        ref = Referee(Season([*yard.ROWS, gate, eligible, checked, award]), yard.geometry())
        for holds in (True, False):
            answer = ref.run(calls({"state": gate.id, "holder": "thing.ledge blue 1", "holds": holds}))["readings"][0]
            self.assertNotIn("error", answer["score"])
            expected = [("BLUE", 1, True, True)] if holds else []
            self.assertEqual(credited(answer, gate.id), expected)


class DistinctCopies(unittest.TestCase):
    def test_two_supported_robots_need_the_same_bar_even_if_they_touch(self):
        """Catches plain contact joining robots that are actually supported by different copies."""
        via = replace(ON_BAR.test.conditions[0], via=(yard.own(yard.ROBOT),))
        on_bar = replace(ON_BAR, test=replace(ON_BAR.test, conditions=(via,)))
        pair = _per_copy(PAIRED.id, on_bar, BARS, 2)
        award = yard._checked("award.paired-on-bar", pair, 2)
        season = Season([*yard.ROWS, BAR_A, BAR_B, BARS, on_bar, pair, award])
        b2 = yard.robot("B2", touches=[{"other": "thing.bar-b blue 1", "kind": "SUPPORT"}])
        for running in (True, False):
            ref = Referee(season, yard.geometry(), running=running)
            for touches, count in (([{"other": "thing.bar-a blue 1", "kind": "SUPPORT"},
                                     {"other": "B2", "kind": "CONTACT"}], 0),
                                   ([{"other": "thing.bar-a blue 1", "kind": "SUPPORT"},
                                     {"other": "thing.bar-b blue 1", "kind": "CONTACT"}], 0),
                                   ([{"other": "B2", "kind": "SUPPORT"}], 1)):
                b1 = yard.robot("B1", touches=touches)
                found = ref.run(calls(robots={"B1": b1, "B2": b2}))["readings"][0]["credits"]
                self.assertEqual(sum(c["count"] for c in found if c["achievement"] == pair.id), count)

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
