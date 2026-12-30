"""Route allow-lists on an invented field with an authored passage."""

from dataclasses import replace
import unittest

from game_model import Blank, Judge, Must, Requirement, Route, Season, Stage
from game_model.geometry_types import GeometryItem, GeometryKind, ItemSource
from game_model.referee import Referee, RefereeInputError
from game_model.vocab import Alliance
from tests.game_model import referee_yard as yard
from tests.game_model.test_referee_person_custody import LOADER, ROSTER


MOUTH = "thing.goal-mouth blue 1"
ROUTE = Route(id="route.feed", label="supply passage", sources=yard.S, pieces=(yard.ORB,),
              from_place=yard.own(yard.YARD), to_place=yard.own(yard.PAD), through=(yard.own(yard.MOUTH),),
              moved_by=LOADER, during=(yard.MAIN,), takes=Blank.NOT_STATED)
REQUIREMENT = Requirement(id="req.feed", label="permitted deliveries", sources=yard.S, actor=LOADER,
                          must=Must.ONLY_THESE, among=(yard.ORB,), involves=(ROUTE,), when=(Stage.WHOLE_MATCH,),
                          excludes=(), demands=(), conditions=(), judged_by=Judge.OFFICIALS, allowance=(),
                          consequences=(yard.Tier(when=(), applies_if=(), stated="", combine=yard.Combine.REPLACE,
                          effects=(yard.Sanction(penalty=yard.MINOR, times=yard.Times.ONCE,
                                                 whom=yard.Whom.VIOLATING_ALLIANCE),)),))
OPENING = GeometryItem(of=yard.MOUTH.id, alliance=Alliance.BLUE, copy=1, kind=GeometryKind.OPENING,
                       source=ItemSource(cited=(yard.SRC.id,)),
                       outline=((2., .5, 0.), (2., 1.5, 0.), (2., 1.5, .6), (2., .5, .6)), through=(1., 0., 0.))


def ref(running=True):
    g = yard.geometry()
    g = replace(g, items=(*g.items, OPENING))
    return Referee(Season([*yard.ROWS, LOADER, ROUTE, REQUIREMENT]), g, running=running)


def start(crossing=11., direction="REVERSE", actor="BL1"):
    mouth = {"t": crossing, "pieces": {"o1": yard.orb(2., 1.)},
             "events": [{"key": MOUTH, "piece": "o1", "at": crossing, "person": actor, "direction": direction}]}
    delivery = {"piece": "o1", "person": actor, "released_at": crossing - .2, "released_from": [3., .5, .1],
                "crossings": [{"key": MOUTH, "at": crossing}]}
    arrival = {"t": crossing + .2, "pieces": {"o1": yard.orb(1., 2.5)}, "deliveries": [delivery]}
    return [{**yard.full(0., pieces={"o1": yard.orb(3., .5)}), "people": ROSTER}, mouth, arrival]


class NativeRouteVerdict(unittest.TestCase):
    def test_controlled_opening_time_and_direction(self):
        """Control: catches a check that fails to detect led opening time and direction."""
        for crossing, direction, status in ((11., "REVERSE", "ALLOWED"), (10., "REVERSE", "VIOLATION"),
                                             (11., "FORWARD", "VIOLATION")):
            with self.subTest(crossing=crossing, direction=direction):
                stream = start(crossing, direction)
                match = ref().begin()
                for incoming in stream:
                    reply = match.step(incoming)
                verdict, = reply["readings"][0]["delivery_verdicts"]
                self.assertEqual(verdict["status"], status)
                self.assertEqual(verdict["at"], crossing)
                self.assertEqual(len(reply["readings"][0]["violations"]), int(status == "VIOLATION"))
                duplicate = {**stream[-1], "t": stream[-1]["t"] + .01}
                self.assertNotIn("delivery_verdicts", match.step(duplicate)["readings"][0])
                self.assertEqual(match.end(), ref(running=False).run([*stream, duplicate]))

    def test_delivery_requires_a_fresh_arrival_and_an_identified_crossing(self):
        """Catches a regression where delivery requires a fresh arrival and an identified crossing no longer holds."""
        match = ref().begin()
        initial, crossing, arrival = start()
        match.step(initial)
        event, = crossing["events"]
        event.pop("person")
        match.step(crossing)
        missing_position = {k: value for k, value in arrival.items() if k != "pieces"}
        with self.assertRaisesRegex(RefereeInputError, "fresh piece position"):
            match.step(missing_position)
        verdict, = match.step(arrival)["readings"][0]["delivery_verdicts"]
        self.assertEqual(verdict["status"], "UNRESOLVED")
        self.assertEqual(match.end()["readings"][0]["violations"], [])
