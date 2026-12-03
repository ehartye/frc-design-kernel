"""Referee defects a real-season stream found, each tested on the invented season (referee_yard.py) with more invented
rows: a field-system state the engine asserts, credit periods within an Award's own windows, groupings of field
things, and a part's role through the wholes it is part of. Each test names the failure it catches and has a
control."""

import unittest
from dataclasses import replace

from game_model import (Achievement, Actor, Award, Band, Belonging, Blank, Count, CountedUntil, Dimension, Duration, Exactness,
                        Instant, InState, InZone, Judge, MatchLevel, Measure, Nature, Observed, Period, PeriodKind,
                        Pause, Points, Season, Support, Tested, Thing, ThingKind, Touches, ZoneTest)
from game_model.referee import Referee, RefereeInputError
from game_model.vocab_select import CreditEvent
from tests.game_model import referee_yard as yard

S, NA = yard.S, Blank.NOT_APPLICABLE
BOTH = (MatchLevel.QUALIFICATION, MatchLevel.PLAYOFF)


def _thing(ident: str, kind=ThingKind.FIXED_STRUCTURE, part_of=None, **more) -> Thing:
    return Thing(id=ident, label=ident.split(".")[1], sources=S, kind=kind, belongs=Belonging.EACH_ALLIANCE,
                 copies=Count(1), part_of=(yard.FIELD,) if part_of is None else part_of, **more)


def _window(ident: str, start: int, end: int) -> Period:
    return Period(id=ident, label=ident.split(".")[1], sources=S, kind=PeriodKind.WINDOW, start=Instant(start),
                  end=Instant(end), control=NA)


def _state(ident: str, actor: Actor, *conditions, **test) -> Achievement:
    return Achievement(id=ident, label=ident.split(".")[1], sources=S, actor=actor, test=Observed(
        nature=Nature.STATE, judged_by=Judge.OFFICIALS, conditions=tuple(conditions), **test))


def _checked(ident: str, achievement: Achievement) -> Award:
    return yard._checked(ident, achievement, 3)


# 1. an alliance state the field system declares once (no typed condition), and a scoring that needs it
LEADER = Achievement(id="ach.leader", label="leader", sources=S, actor=Actor.ALLIANCE, test=Observed(
    nature=Nature.STATE, judged_by=Judge.FIELD_SYSTEM, decided_at=Instant(10), one_alliance=True))
BELL = _thing("thing.bell")
BELL_MOUTH = _thing("thing.bell-mouth", ThingKind.FEATURE, (BELL,))
LED_ORB = Achievement(id="ach.led-orb", label="led-orb", sources=S, actor=Actor.ALLIANCE, test=Observed(
    nature=Nature.EVENT, judged_by=Judge.FIELD_SYSTEM, involves=(yard.ORB, yard.own(BELL)),
    conditions=(InState(robot=Tested.ACTOR, state=LEADER, holds=True),)))
LED_AWARD = yard._sensed("award.led-orb", LED_ORB, 2, yard.MAIN)

# 2. an award paid in two windows of Main, counted until 2 s after the last one ends
W1, W2, W3 = _window("period.w1", 10, 20), _window("period.w2", 20, 30), _window("period.w3", 30, 40)
CHIME = _thing("thing.chime")
CHIME_MOUTH = _thing("thing.chime-mouth", ThingKind.FEATURE, (CHIME,))
CHIMED = Achievement(id="ach.chimed", label="chimed", sources=S, actor=Actor.ALLIANCE, test=Observed(
    nature=Nature.EVENT, judged_by=Judge.FIELD_SYSTEM, involves=(yard.ORB, yard.own(CHIME))))
CHIME_AWARD = Award(id="award.chimed", label="chimed", sources=S, achievement=CHIMED, value=Points(1),
                    during=(W1, W3), assessed=CountedUntil(until=Instant(42)), levels=BOTH,
                    credit_event=CreditEvent.SENSED)

# 3. a group of field things (two rails, one with a cap on it), rested on, and a robot touching nothing else
RAIL_A, RAIL_B = _thing("thing.rail-a"), _thing("thing.rail-b")
CAP = _thing("thing.rail-cap", part_of=(RAIL_A,))
RAILS = Thing(id="thing.rails", label="rails", sources=S, kind=ThingKind.GROUPING, belongs=Belonging.EACH_ALLIANCE,
              copies=Blank.NOT_APPLICABLE, part_of=(), members=(RAIL_A, RAIL_B))
ON_RAILS = _state("ach.on-rails", Actor.ROBOT, Touches(robot=Tested.ACTOR, part=yard.ROBOT, things=(yard.own(RAILS),),
                                                       excludes=(), via=(), within=(), touching=True,
                                                       support=Support.SOME))
ONLY_RAILS = _state("ach.only-rails", Actor.ROBOT, Touches(robot=Tested.ACTOR, part=yard.ROBOT, things=(),
                                                           excludes=(yard.own(RAILS),), via=(), within=(),
                                                           touching=False))

# 4. a bumper cover (part of the bumpers, no role of its own) and an arm (part of the robot, no role)
COVER = Thing(id="thing.bumper-cover", label="bumper cover", sources=S, kind=ThingKind.ROBOT_PART,
              belongs=Belonging.EACH_ROBOT, copies=Blank.NOT_APPLICABLE, part_of=(yard.BUMPERS,))
ARM = Thing(id="thing.arm", label="arm", sources=S, kind=ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT,
            copies=Blank.NOT_APPLICABLE, part_of=(yard.ROBOT,))
COVER_IN = _state("ach.cover-in-yard", Actor.ROBOT,
                  InZone(robot=Tested.ACTOR, part=COVER, test=ZoneTest.PARTLY_IN, zones=(yard.own(yard.YARD),)))
ARM_IN = _state("ach.arm-in-yard", Actor.ROBOT,
                InZone(robot=Tested.ACTOR, part=ARM, test=ZoneTest.PARTLY_IN, zones=(yard.own(yard.YARD),)))
COVER_ON_LEDGE = _state("ach.cover-on-ledge", Actor.ROBOT, Touches(
    robot=Tested.ACTOR, part=COVER, things=(yard.own(yard.LEDGE),), excludes=(), via=(), within=(), touching=True))

MORE = [LEADER, BELL, BELL_MOUTH, LED_ORB, LED_AWARD, W1, W2, W3, CHIME, CHIME_MOUTH, CHIMED, CHIME_AWARD, RAIL_A, RAIL_B,
        CAP, RAILS, ON_RAILS, ONLY_RAILS, COVER, ARM, COVER_IN, ARM_IN, COVER_ON_LEDGE,
        *(_checked(f"award.{a.id[4:]}", a) for a in (ON_RAILS, ONLY_RAILS, COVER_IN, ARM_IN, COVER_ON_LEDGE))]
_REF: list = []


def referee() -> Referee:
    if not _REF:
        _REF.append(Referee(Season(yard.ROWS + MORE), yard.geometry()))
    return _REF[0]


def result_of(snaps: list) -> dict:
    out = referee().run(snaps)
    assert len(out["readings"]) == 1
    return out["readings"][0]


def credits(r: dict, achievement: str) -> list:
    return [(c["robot"] or c["alliance"], c["period"], c["count"], c["asserted"]) for c in r["credits"]
            if c["achievement"] == achievement]


def orb_at(t: float, mouth: str, piece: str) -> dict:
    """A snapshot at t with one orb passing a mouth."""
    return yard.full(t, pieces={piece: yard.orb(5.0, 0.0)}, events=[yard.orb_event(t, mouth=mouth, piece=piece)])


class AssertedFieldStates(unittest.TestCase):
    def stream(self, states: list) -> list:
        """The field system declares the leader at 10 s (the snapshot of that tick asserts it); an orb at 20 s."""
        return [yard.full(0.0), {"t": 10.0, "states": states}, orb_at(20.0, "thing.bell-mouth blue 1", "o1"),
                {"t": 60.0}]

    def test_an_asserted_field_state_is_held_and_marked_asserted(self):
        """Catches a field-system state with no typed condition left undecided for good (the snapshot cannot assert
        it), or credited as if computed: asserted for blue from 10 s, the orb at 20 s in blue's bell earns the
        leader's points, marked asserted, and the leader state is in the log. Control: without the assertion
        nothing is credited and the undecided entry names the leader state."""
        r = result_of(self.stream([{"state": "ach.leader", "holder": "BLUE", "holds": True, "at": 10.0}]))
        self.assertEqual(credits(r, "ach.led-orb"), [("BLUE", "period.main", 1, True)])
        self.assertEqual([c[0] for c in credits(r, "ach.leader")], ["BLUE"])
        self.assertIn({"state": "ach.leader", "holder": "BLUE", "change": "BEGIN", "at": 10.0}, r["timeline"])
        paid = {x["row"]: x["amount"]["si"] for x in r["score"]["alliances"]["BLUE"]["lines"]}
        self.assertEqual(paid.get("award.led-orb"), 2)
        control = result_of(self.stream([]))
        self.assertEqual(credits(control, "ach.led-orb"), [])
        listed = [u for u in control["undecided"] if u["test"] == "ach.led-orb"]
        self.assertTrue(listed and "ach.leader" in listed[0]["missing"])

    def test_a_typed_or_doubled_assertion_is_refused(self):
        """Catches an engine overriding a state the referee decides from its conditions, or asserting a one-alliance
        state for both alliances: each is refused, naming the state. Control: the leader asserted for one alliance
        is taken."""
        for bad, words in (([{"state": "ach.in-yard", "holder": "B1", "holds": True}], "ach.in-yard"),
                           ([{"state": "ach.leader", "holder": "BLUE", "holds": True},
                             {"state": "ach.leader", "holder": "RED", "holds": True}], "one alliance")):
            first = yard.full(0.0)
            first["states"] = bad
            with self.assertRaisesRegex(RefereeInputError, words):
                referee().begin().step(first)
        first = yard.full(0.0)
        first["states"] = [{"state": "ach.leader", "holder": "RED", "holds": True}]
        self.assertEqual(referee().begin().step(first)["t"], 0.0)  # control


class CreditPeriods(unittest.TestCase):
    def test_batched_events_only_use_the_running_portions_of_a_paused_state(self):
        """Catches a pause before its timeout being mistaken for running time in a batched event."""
        pause = Pause(on_any=(yard._count_of(yard.ON_SWITCH),), resumed_by=(), mover=NA, ends_after=Duration(3))
        gate = yard._alliance("ach.open-gate", begun_by=(yard._count_of(yard.ON_PAD),), pauses=(pause,))
        event = yard._event("ach.open-ball", BELL, InState(robot=Tested.ACTOR, state=gate, holds=True))
        ref = Referee(Season([*yard.ROWS, BELL, BELL_MOUTH, gate, event]), yard.geometry())
        opening = yard.full(0, robots={"B1": yard.robot("B1", 0.6, 2.1)})
        suspended = {"B1": yard.robot("B1", 0.6, -2.9)}

        def batch(t, *moments, **facts):
            pieces = {f"o{n}": yard.orb(5) for n in moments}
            events = [yard.orb_event(n, "thing.bell-mouth blue 1", f"o{n}") for n in moments]
            return {"t": t, "pieces": pieces, "events": events, **facts}

        before_pause = batch(5, 2, robots=suspended)
        dense = [batch(2, 2), {"t": 5, "robots": suspended}, *(batch(n, n) for n in (6, 8, 9)), {"t": 10}]
        for snapshots, expected, transition in (
            ([before_pause, batch(10, 6, 8, 9)], [2], ("END", 8)),
            (dense, [2], ("END", 8)),
            ([before_pause, batch(7, 6, 7, robots={"B1": yard.robot("B1")})], [2, 7], ("RESUME", 7)),
        ):
            answer = ref.run([opening, *snapshots, {"t": 60}])["readings"][0]
            self.assertEqual([e["at"] for e in answer["events"] if event.id in e["credited"]], expected)
            changes = [(s["change"], s["at"]) for s in answer["timeline"] if s["state"] == gate.id]
            self.assertEqual(changes, [("BEGIN", 0), ("PAUSE", 5), transition])

    def test_the_event_that_ends_a_state_is_classified_before_ending_it(self):
        """Catches one event counted in both state-dependent alternatives after it ends the state."""
        active = replace(LEADER, test=replace(LEADER.test, decided_at=NA))
        led = replace(LED_ORB, test=replace(LED_ORB.test, conditions=(
            InState(robot=Tested.ACTOR, state=active, holds=True),)))
        plain = replace(led, id="ach.plain-orb", test=replace(led.test, conditions=(
            InState(robot=Tested.ACTOR, state=active, holds=False),)))
        end = Dimension(id="dim.one-orb", label="one orb ends the leader state", sources=S, of=led,
                        measure=Measure.OCCURRENCES, reference=yard.own(active),
                        value=Band(nominal=Count(1), least=Count(1), most=Count(1), exactness=Exactness.EXACT))
        ref = Referee(Season([*yard.ROWS, BELL, BELL_MOUTH, active, led, plain, end]), yard.geometry())
        first, second = (yard.orb_event(t, "thing.bell-mouth blue 1", p) for t, p in ((19.0, "one"), (20.0, "two")))
        stream = [yard.full(0.0), {"t": 10, "states": [{"state": active.id, "holder": "BLUE"}]},
                  {"t": 20, "pieces": {p: yard.orb(5.0) for p in ("one", "two")}, "events": [first, second]}]
        answer = ref.run(stream)["readings"][0]
        self.assertEqual([event["credited"] for event in answer["events"]], [[led.id], [plain.id]])

    def test_an_unawarded_event_keeps_its_own_window(self):
        """Catches an unawarded event filed under its enclosing phase and rejected by score."""
        windowed = replace(CHIMED, test=replace(CHIMED.test, when=(W2,)))
        ref = Referee(Season([*yard.ROWS, W2, CHIME, CHIME_MOUTH, windowed]), yard.geometry())
        stream = [yard.full(0.0), orb_at(15.0, "thing.chime-mouth blue 1", "outside"),
                  orb_at(25.0, "thing.chime-mouth blue 1", "inside"), {"t": 60.0}]
        result = ref.run(stream)["readings"][0]
        self.assertEqual(credits(result, windowed.id), [("BLUE", W2.id, 1, True)])
        self.assertNotIn("error", result["score"])
        self.assertEqual(result["events"][0]["credited"], [])

    def test_an_event_is_credited_to_its_own_window_or_its_grace_only(self):
        """Catches an Award's counted-until stretched over every window it pays (an event in a window the Award does
        not pay credited to an earlier one): orbs at 15 and 21 s (2 s grace after window 1) go to window 1, at 35
        and 41 s to window 3; the orb at 25 s (window 2, unpaid) and at 43 s (past the count) earn nothing.
        Control: the 21 s orb, outside window 1 but inside its grace, is credited."""
        snaps = [yard.full(0.0)] + [orb_at(t, "thing.chime-mouth blue 1", f"o{int(t)}") for t in (15, 21, 25, 35, 41, 43)]
        r = result_of(snaps)
        self.assertEqual(sorted(credits(r, "ach.chimed")), [("BLUE", "period.w1", 2, True), ("BLUE", "period.w3", 2, True)])
        paid = {e["at"]: e["credited"] for e in r["events"]}
        self.assertEqual((paid[25.0], paid[43.0]), ([], []))
        self.assertEqual(paid[21.0], ["ach.chimed"])  # control: the grace after window 1


class Groupings(unittest.TestCase):
    def ledger(self, other: str) -> dict:
        """Whether B1, resting on `other` alone, is credited each state (the other robots touch nothing)."""
        touch = {"other": other, "kind": "SUPPORT"}
        r = result_of([yard.full(0.0, {"B1": yard.robot("B1", touches=[touch])}), {"t": 60.0}])
        return {a: any(c[0] == "B1" for c in credits(r, a)) for a in ("ach.on-rails", "ach.only-rails")}

    def test_a_group_of_field_things_is_matched_through_its_members(self):
        """Catches a GROUPING named in Touches.things or excludes never matched to its members: resting on its own
        second rail, or on a cap that is part of its first rail, is on the rails and touching nothing but them.
        Control: the red rail is neither, and the ledge is not 'nothing but the rails'."""
        for key in ("thing.rail-b blue 1", "thing.rail-cap blue 1"):
            self.assertEqual(self.ledger(key), {"ach.on-rails": True, "ach.only-rails": True}, key)
        self.assertEqual(self.ledger("thing.rail-b red 1"), {"ach.on-rails": False, "ach.only-rails": False})
        self.assertFalse(self.ledger("thing.ledge blue 1")["ach.only-rails"])  # control


class RolesThroughWholes(unittest.TestCase):
    def test_a_part_takes_the_role_of_the_whole_it_is_part_of(self):
        """Catches a part with no role of its own (a cover, part of the bumpers) left without a footprint or a
        touching part: the cover is in the yard by the BUMPERS footprint, and touches the ledge when the bumpers
        do. Control: an arm, part of the robot (which lists no role), stays undecided and is listed."""
        bumpers = {"plan": yard.box(2.5, 3.3, -0.4, 0.4), "band": [0.0, 0.2]}
        b1 = yard.robot("B1", touches=[{"other": "thing.ledge blue 1", "kind": "CONTACT", "part": "BUMPERS"}])
        b1["parts"]["BUMPERS"] = bumpers
        r = result_of([yard.full(0.0, {"B1": b1}), {"t": 60.0}])
        self.assertEqual([c[0] for c in credits(r, "ach.cover-in-yard")], ["B1"])
        self.assertEqual([c[0] for c in credits(r, "ach.cover-on-ledge")], ["B1"])
        self.assertEqual(credits(r, "ach.arm-in-yard"), [])  # control
        self.assertIn("thing.arm", " ".join(u["missing"] for u in r["undecided"] if u["test"] == "ach.arm-in-yard"))


if __name__ == "__main__":
    unittest.main()
