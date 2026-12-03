"""A checked count uses the copy that its piece state describes."""

import json
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from game_model import (Achievement, Actor, AnyOf, Cap, CapScope, CheckedAt, Count, InState, InZone, Instant, Nature,
                        Observed, Season, Support, Tested, Touches, ZoneTest)
from game_model.geometry import read_geometry
from game_model.referee import Referee
from game_model.vocab_select import CreditEvent
from tests.game_model import referee_yard as yard
from tests.game_model.test_referee_counts import _per_copy


PEDESTAL = replace(yard.LEDGE, id="thing.pedestal", label="pedestal", copies=Count(3))
RECESS = replace(yard.YARD, id="zone.recess", label="recess", copies=Count(3), part_of=(PEDESTAL,))


def piece_state(name, *conditions):
    return Achievement(id=f"ach.{name}", label=name, sources=yard.S, actor=Actor.PIECE,
                       test=Observed(nature=Nature.STATE, judged_by=yard.ON_LEDGE.test.judged_by,
                                     conditions=conditions, involves=(yard.ORB,)))


INSIDE = piece_state("inside-recess", InZone(robot=Tested.ACTOR, part=yard.ORB, test=ZoneTest.PARTLY_IN,
                                              zones=(yard.own(RECESS),)))
BORNE = piece_state("borne-in-recess", Touches(robot=Tested.ACTOR, part=yard.ORB, things=(yard.own(PEDESTAL),),
                                             excludes=(), via=(), within=(yard.own(RECESS),), touching=True,
                                             support=Support.SOME))
PLACED = piece_state("placed", AnyOf(cases=(
    InState(robot=Tested.ACTOR, state=INSIDE, holds=True),
    InState(robot=Tested.ACTOR, state=BORNE, holds=True),
    Touches(robot=Tested.ACTOR, part=yard.ORB, things=(BORNE,), excludes=(), via=(), within=(),
            touching=True, support=Support.SOME),
)))
COUNTED = _per_copy("ach.placed-on-pedestal", PLACED, PEDESTAL, 1)
AWARD = yard._checked("award.placed-on-pedestal", COUNTED, 7)
CAP = Cap(id="cap.placed-on-pedestal", label="one per pedestal", sources=yard.S, over=(AWARD,),
          per=CapScope.EACH_ALLIANCE, most=Count(1), each_copy_of=PEDESTAL)


def field(root):
    authored = yard.authored()
    for number in range(1, 4):
        for side, sign in (("blue", 1), ("red", -1)):
            plan = yard.box(number - 0.25, number + 0.25, -0.25, 0.25)
            authored["items"].append({"of": RECESS.id, "alliance": side, "copy": number, "kind": "shape",
                                      "source": {"cited": [yard.SRC.id]}, "pieces": [
                                          {"plan": [[sign * x, sign * y] for x, y in plan], "band": [0.0, 10.0]}]})
    for name, body in (("authored", authored), ("extracted", yard.EXTRACTED)):
        (root / f"{name}.json").write_text(json.dumps(body), encoding="utf-8")
    return read_geometry(root)


def touch(other, kind, x):
    return {"other": other, "kind": kind, "at": [x, 0.0, 0.1]}


class PieceCopyAttribution(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        cls.geometry = field(Path(cls.temp.name))
        cls.season = Season([*yard.ROWS, PEDESTAL, RECESS, INSIDE, BORNE, PLACED, COUNTED, AWARD, CAP])

    def check_copies(self, pieces, expected):
        sparse = [yard.full(0.0), {"t": 30.0, "pieces": pieces}, {"t": 60.0}]
        full = [yard.full(0.0), yard.full(30.0, pieces=pieces), yard.full(60.0, pieces=pieces)]
        actual = []
        for running in (True, False):
            referee = Referee(self.season, self.geometry, running=running)
            result = referee.run(sparse)
            self.assertEqual(result, referee.run(full))
            actual.append(result)
        self.assertEqual(*actual)
        blue = next(a for a in actual[0]["readings"][0]["log"]["alliances"] if a["alliance"] == "BLUE")
        copies = [h["copy"] for h in blue["happened"] if h["achievement"] == COUNTED.id]
        self.assertEqual(copies, expected)

    def test_a_piece_located_in_a_recess_needs_no_contact(self):
        """Catches a position-proven piece dropped for lack of any edge, or credited at an unrelated edge."""
        self.check_copies({"orb": yard.orb(1.0)}, [1])
        self.check_copies({"orb": yard.orb(1.0) | {"touches": [touch("thing.pedestal blue 3", "CONTACT", 3)]}}, [1])
        self.check_copies({"orb": yard.orb(0.5)}, [])

    def test_only_the_pedestal_with_qualifying_support_is_credited(self):
        """Catches a piece borne by one copy also credited at a different copy that merely touches it."""
        support = touch("thing.pedestal blue 2", "SUPPORT", 2)
        contact = touch("thing.pedestal blue 3", "CONTACT", 3)
        self.check_copies({"orb": yard.orb(0.5) | {"touches": [support, contact]}}, [2])
        self.check_copies({"orb": yard.orb(0.5) | {"touches": [contact]}}, [])
        self.check_copies({"orb": yard.orb(0.5) | {"touches": [touch(support["other"], "SUPPORT", 3)]}}, [])

    def test_modes_label_position_and_support_credits_separately(self):
        """Catches a position-only copy masking the assertion used to credit a different copy."""
        support = touch("thing.pedestal blue 2", "SUPPORT", 2)
        pieces = {"position": yard.orb(1.0), "support": yard.orb(0.5) | {"touches": [support]}}
        for running in (True, False):
            ref = Referee(self.season, self.geometry, running=running)
            answer = ref.run([yard.full(0.0), {"t": 30, "pieces": pieces}, {"t": 60}])["readings"][0]
            credits = [c for c in answer["credits"] if c["achievement"] == COUNTED.id]
            self.assertEqual([(c["asserted"], c["count"]) for c in credits], [(False, 1), (True, 1)])
            self.assertEqual(answer["score"]["alliances"]["BLUE"]["match_points"]["si"], 14)

    def test_a_supported_piece_inherits_the_supporting_pieces_copy(self):
        """Catches support through a qualifying piece losing its copy or spreading to a nearby pedestal."""
        support = touch("thing.pedestal blue 2", "SUPPORT", 2)
        same = touch("base", "SUPPORT", 2)
        extra = touch("thing.pedestal blue 3", "CONTACT", 3)
        self.check_copies({"base": yard.orb(0.5) | {"touches": [support]},
                           "orb": yard.orb(0.5) | {"touches": [same, extra]}}, [2])

    def test_a_direct_support_state_can_locate_the_piece_it_bears(self):
        """Catches the running tally skipping a piece with a qualifying support chain but no own field edge."""
        direct = replace(BORNE, test=replace(BORNE.test, conditions=(replace(BORNE.test.conditions[0], within=()),)))
        borne = piece_state("directly-borne", AnyOf(cases=(
            InState(robot=Tested.ACTOR, state=direct, holds=True),
            replace(PLACED.test.conditions[0].cases[-1], things=(direct,)),
        )))
        pair = _per_copy(COUNTED.id, borne, PEDESTAL, 2)
        award = replace(AWARD, achievement=pair)
        season = Season([*yard.ROWS, PEDESTAL, RECESS, direct, borne, pair, award, replace(CAP, over=(award,))])
        pieces = {"base": yard.orb(0.5) | {"touches": [touch("thing.pedestal blue 2", "SUPPORT", 2)]},
                  "orb": yard.orb(0.5) | {"touches": [touch("base", "SUPPORT", 2)]}}
        for running in (True, False):
            ref = Referee(season, self.geometry, running=running)
            for present, expected in ((pieces, [2]), ({"base": pieces["base"]}, [])):
                answer = ref.run([yard.full(0.0), {"t": 30.0, "pieces": present}, {"t": 60.0}])["readings"][0]
                blue = next(a for a in answer["log"]["alliances"] if a["alliance"] == "BLUE")
                self.assertEqual([h["copy"] for h in blue["happened"] if h["achievement"] == pair.id], expected)

    def test_a_negative_guard_reads_every_copy_and_keeps_its_provenance(self):
        """Catches a scoped positive proof restricting a negated state to the same pedestal or losing its assertion."""
        clear = piece_state("in-recess-without-support", InState(robot=Tested.ACTOR, state=INSIDE, holds=True),
                            InState(robot=Tested.ACTOR, state=BORNE, holds=False))
        counted = _per_copy(COUNTED.id, clear, PEDESTAL, 1)
        award = replace(AWARD, achievement=counted)
        season = Season([*yard.ROWS, PEDESTAL, RECESS, INSIDE, BORNE, clear, counted, award,
                         replace(CAP, over=(award,))])
        support = touch("thing.pedestal blue 2", "SUPPORT", 2)
        for running in (True, False):
            ref = Referee(season, self.geometry, running=running)
            for touches, expected in (([], [True]), ([support], [])):
                orb = yard.orb(1.0) | {"touches": touches}
                answer = ref.run([yard.full(0.0, pieces={"orb": orb}), {"t": 60}])["readings"][0]
                self.assertEqual([x["asserted"] for x in answer["credits"] if x["achievement"] == counted.id], expected)

    def test_reached_credits_each_filled_copy_at_its_own_first_reach(self):
        """Catches the first copy's phase used for every copy, or lost opening credit when its occupant returns."""
        opening = replace(AWARD, id="award.pedestal-opening", during=(yard.OPENING,),
                          assessed=CheckedAt(at=Instant(60), reached_by=Instant(10)), credit_event=CreditEvent.REACHED)
        main = replace(AWARD, during=(yard.MAIN,), credit_event=CreditEvent.REACHED)
        rows = [*yard.ROWS, PEDESTAL, RECESS, INSIDE, BORNE, PLACED, COUNTED, opening, main]
        opening_pieces = {"keep": yard.orb(1.0), "lose": yard.orb(3.0)}
        ending_pieces = {"return": yard.orb(1.0), "late": yard.orb(2.0)}
        sparse = [yard.full(0.0), {"t": 5.0, "pieces": opening_pieces},
                  {"t": 12.0, "pieces": {"keep": None, "lose": None}},
                  {"t": 35.0, "pieces": ending_pieces}, {"t": 60.0}]
        full = [yard.full(t, pieces=pieces) for t, pieces in ((0, {}), (5, opening_pieces), (12, dict.fromkeys(opening_pieces)),
                                                           (35, ending_pieces), (60, ending_pieces))]
        for caps in ([replace(CAP, over=(opening, main))], []):
            for running in (True, False):
                ref = Referee(Season(rows + caps), self.geometry, running=running)
                answer = ref.run(sparse)
                self.assertEqual(answer, ref.run(full))
                reading = answer["readings"][0]
                blue = next(a for a in reading["log"]["alliances"] if a["alliance"] == "BLUE")
                lines = [h for h in blue["happened"] if h["achievement"] == COUNTED.id]
                expected = ([(1, yard.OPENING.id), (2, yard.MAIN.id)] if caps else
                            [(0, yard.MAIN.id), (0, yard.OPENING.id)])
                self.assertEqual(sorted((h.get("copy", 0), h["period"]) for h in lines), expected)
                self.assertEqual(reading["score"]["alliances"]["BLUE"]["match_points"]["si"], 14)
