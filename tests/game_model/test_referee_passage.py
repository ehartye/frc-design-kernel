"""Compound field events are decided from the same piece's observed entry and detector crossing."""

from dataclasses import replace
import unittest

from game_model import Blank, Count, CountedUntil, InState, Instant, PiecePassage, Season, Tested, ThingKind
from game_model.referee import Referee, passage_stage_roles
from game_model.scoring import CreditLead
from tests.game_model import referee_yard as yard
from tests.game_model.helpers import swap


GOAL = replace(yard.GOAL, id="thing.passage-goal", copies=Count(2))
MOUTH = replace(yard.MOUTH, id="thing.passage-mouth", part_of=(GOAL,), copies=Count(2))
COUNTER = replace(yard._thing("thing.counter", ThingKind.FEATURE, (GOAL,)), copies=Count(2))
LEFT = replace(yard._thing("thing.left-channel", ThingKind.FEATURE, (COUNTER,)), copies=Count(2))
RIGHT = replace(yard._thing("thing.right-channel", ThingKind.FEATURE, (COUNTER,)), copies=Count(2))
PASSAGE = PiecePassage(entry=yard.own(MOUTH), detector=yard.own(COUNTER), within=GOAL)
EARLY = replace(yard.ORB_IN, id="ach.early-passage", test=replace(yard.ORB_IN.test, involves=(yard.ORB,),
                                                               passage=PASSAGE))
LATE = replace(EARLY, id="ach.late-passage")
FIRST = replace(yard._sensed("award.first-passage", EARLY, 2, yard.OPENING),
                assessed=CountedUntil(until=Instant(12)), competition="goal-passage")
SECOND = replace(yard._sensed("award.second-passage", LATE, 3, yard.MAIN), competition="goal-passage")
SEPARATE = yard._event("ach.independent", COUNTER)
EXTRA = yard._sensed("award.independent", SEPARATE, 5, yard.MAIN)


def field_key(row, side="blue", copy=1):
    return f"{row.id} {side} {copy}"


def crossing(t, row=MOUTH, *, piece="a", direction="FORWARD", side="blue", copy=1, entry=None):
    event = {"at": t, "key": field_key(row, side, copy), "piece": piece, "direction": direction}
    if entry is not None:
        event["entry"] = {"key": entry["key"], "at": entry["at"]}
    return event


def tick(t, *events, **facts):
    return {"t": t, "events": list(events), **facts}


class PassageTests(unittest.TestCase):
    def run_case(self, *ticks, extra=(), awards=(FIRST, SECOND), assembly_copies=Count(2)):
        season = Season([*yard.ROWS, GOAL, MOUTH, COUNTER, LEFT, RIGHT, *awards, *extra])
        if assembly_copies != GOAL.copies:
            season = swap(season, GOAL.id, copies=assembly_copies)
        parts = [yard.full(0, pieces={"a": yard.orb(), "b": yard.orb()}), *ticks, tick(60)]
        outputs = [Referee(season, None, running=mode).run(parts)["readings"][0] for mode in (True, False)]
        self.assertEqual(*outputs)
        return outputs[0]

    def awarded(self, result):
        return {row["achievement"]: row["count"] for row in result["credits"]
                if row["achievement"] in {EARLY.id, LATE.id, SEPARATE.id}}

    def points(self, result):
        return result["score"]["alliances"]["BLUE"]["match_points"]["si"]

    def test_a_complete_passage_uses_the_terminal_time_and_active_award(self):
        """Catches rim credit, entry time used as score time, or grace also paying an active occurrence."""
        a = crossing(9)
        early = self.run_case(tick(9, a), tick(9.5, crossing(9.5, LEFT, entry=a)))
        self.assertEqual(self.awarded(early), {EARLY.id: 1})
        self.assertEqual(self.points(early), 2)
        late = self.run_case(tick(9, a), tick(10.5, crossing(10.5, LEFT, entry=a)))
        self.assertEqual(self.awarded(late), {LATE.id: 1})
        self.assertEqual(self.points(late), 3)
        self.assertEqual(late["events"][-1]["entry"], {"key": a["key"], "at": 9})
        self.assertEqual(late["events"][0]["credited"], [])
        grace = self.run_case(tick(9, a), tick(10.5, crossing(10.5, LEFT, entry=a)), awards=(FIRST,))
        self.assertEqual(self.awarded(grace), {EARLY.id: 1})
        self.assertEqual(self.points(grace), 2)

    def test_missing_or_contradictory_stages_do_not_pay(self):
        """Catches partial, wrong-piece, wrong-copy, reverse or time-reversed observations treated as a passage."""
        a = crossing(9)
        correct = crossing(10, LEFT, entry=a)
        self.assertEqual(self.awarded(self.run_case(tick(9, a), tick(10, correct))), {LATE.id: 1})
        controls = {
            "entry only": (tick(9, a),),
            "sensor only": (tick(10, correct),),
            "missing link": (tick(9, a), tick(10, crossing(10, LEFT))),
            "wrong piece": (tick(9, a), tick(10, crossing(10, LEFT, entry=a, piece="b"))),
            "wrong side": (tick(9, a), tick(10, crossing(10, LEFT, entry=a, side="red"))),
            "wrong copy": (tick(9, a), tick(10, crossing(10, LEFT, entry=a, copy=2))),
            "wrong way in": (tick(9, crossing(9, direction="REVERSE")), tick(10, correct)),
            "wrong way out": (tick(9, a), tick(10, crossing(10, LEFT, entry=a, direction="REVERSE"))),
            "same time": (tick(9, a, crossing(9, LEFT, entry=a)),),
            "detector first": (tick(8, crossing(8, LEFT, entry=a)), tick(9, a)),
        }
        for name, ticks in controls.items():
            with self.subTest(name=name):
                self.assertEqual(self.awarded(self.run_case(*ticks)), {})
        missing = self.run_case(tick(10, correct))
        self.assertTrue(any("entry" in row["missing"] for row in missing["undecided"]))
        wrong = self.run_case(*controls["wrong copy"])
        self.assertFalse(any(row["test"] in {EARLY.id, LATE.id} for row in wrong["undecided"]))

    def test_forecast_matches_a_grace_award_and_its_active_competitor(self):
        """The field decision determines whether the active passage displaces the grace award."""
        lead = yard._alliance("ach.passage-opening-lead", decided_at=Instant(10), one_alliance=True,
                              credit_lead=CreditLead(achievement=EARLY, period=yard.OPENING))
        late = replace(LATE, test=replace(LATE.test, conditions=(InState(robot=Tested.ACTOR, state=lead, holds=True),)))
        season = Season([*yard.ROWS, GOAL, MOUTH, COUNTER, LEFT, RIGHT, FIRST,
                         replace(SECOND, achievement=late), lead])
        referee = Referee(season, None)
        for alliance, award, points in (("BLUE", FIRST, 2), ("RED", SECOND, 3)):
            with self.subTest(alliance=alliance):
                match = referee.begin()
                match.step({**yard.full(0, pieces={"a": yard.orb()}), "tie_breaks": {lead.id: "RED"}})
                entry = crossing(9, side=alliance.lower())
                match.step(tick(9, entry))
                before, = match.forecast_event_credit(lead.id, alliance, 10.5)["readings"]
                self.assertIsNone(before["eligible"])
                match.step(tick(10))
                predicted, = match.forecast_event_credit(lead.id, alliance, 10.5)["readings"]
                self.assertIs(predicted["eligible"], True)
                self.assertEqual(predicted["awards"], [award.id])
                match.step(tick(10.5, crossing(10.5, LEFT, side=alliance.lower(), entry=entry)))
                match.step(tick(60))
                outcome, = match.end()["readings"]
                self.assertEqual(self.awarded(outcome), {(EARLY.id if alliance == "BLUE" else LATE.id): 1})
                self.assertEqual(outcome["score"]["alliances"][alliance]["match_points"]["si"], points)

    def test_reverse_exit_or_removal_closes_the_observed_attempt(self):
        """Catches an old entry surviving a reported exit or a removed piece's reuse under the same id."""
        a = crossing(9)
        clean, first = tick(10, crossing(10, LEFT, entry=a)), tick(9, a)
        self.assertEqual(self.awarded(self.run_case(first, clean)), {LATE.id: 1})
        cases = (tick(9.5, crossing(9.5, direction="REVERSE")),
                 tick(9.5, pieces={"a": None}), tick(9.5, pieces={"a": yard.orb(holder="B1")}))
        for interrupt in cases:
            with self.subTest(interrupt=interrupt):
                self.assertEqual(self.awarded(self.run_case(first, interrupt,
                                                            tick(10, *clean["events"], pieces={"a": yard.orb()}))), {})

    def test_channels_interleave_and_a_returned_piece_can_enter_again(self):
        """Catches counter duplicates being paid, distinct pieces being collapsed, and permanent per-piece dedup."""
        a, b, c = crossing(11), crossing(11, piece="b"), crossing(14)
        duplicate = crossing(12.1, RIGHT, entry=a)
        result = self.run_case(tick(11, a, b), tick(12, crossing(12, LEFT, entry=a),
                               crossing(12, RIGHT, piece="b", entry=b)), tick(12.1, duplicate),
                               tick(14, c), tick(15, crossing(15, RIGHT, entry=c)))
        self.assertEqual(self.awarded(result), {LATE.id: 3})
        self.assertEqual(self.points(result), 9)
        self.assertEqual([r["credited"] for r in result["events"] if r["at"] == 12.1], [[]])
        self.assertEqual(self.awarded(self.run_case(tick(11, a), tick(12, crossing(12, LEFT, entry=a)),
                                                   tick(12.1, duplicate))), {LATE.id: 1})

    def test_an_independent_achievement_can_credit_the_same_observation(self):
        """Catches grouped award uniqueness swallowing another valid achievement at the same counter."""
        a = crossing(9)
        result = self.run_case(tick(9, a), tick(10, crossing(10, LEFT, entry=a)), extra=(SEPARATE, EXTRA))
        self.assertEqual(self.awarded(result), {LATE.id: 1, SEPARATE.id: 1})
        self.assertEqual(self.points(result), 8)

    def test_a_child_copy_needs_an_existing_assembly_copy(self):
        """Catches valid child copy numbers creating an assembly copy that the season never gives."""
        for copy, expected in ((1, 3), (2, 0)):
            with self.subTest(copy=copy):
                entry = crossing(9, copy=copy)
                frames = (tick(9, entry), tick(10, crossing(10, LEFT, copy=copy, entry=entry)))
                self.assertEqual(self.points(self.run_case(*frames, assembly_copies=Count(1))), expected)
        self.assertEqual(self.points(self.run_case(*frames)), 3)
        unknown = self.run_case(*frames, assembly_copies=Blank.NOT_STATED)
        self.assertEqual(self.points(unknown), 0)
        self.assertTrue(any("assembly copy" in row["missing"] for row in unknown["undecided"]))

    def test_independent_passages_can_share_the_same_entry(self):
        """Catches one independent detector closing another's still-eligible physical entry."""
        other = yard._thing("thing.other-counter", ThingKind.FEATURE, (GOAL,))
        route = replace(PASSAGE, detector=yard.own(other))
        separate = replace(LATE, id="ach.other-passage", test=replace(LATE.test, passage=route))
        award_a = replace(SECOND, competition=Blank.NOT_APPLICABLE)
        award_b = yard._sensed("award.other-passage", separate, 5, yard.MAIN)
        entry = crossing(9)
        first = (tick(9, entry), tick(10, crossing(10, LEFT, entry=entry)),
                 tick(10.5, crossing(10.5, RIGHT, entry=entry)))
        settings = {"awards": (award_a, award_b), "extra": (other,)}
        self.assertEqual(self.points(self.run_case(*first, **settings)), 3)
        second = tick(11, crossing(11, other, entry=entry))
        self.assertEqual(self.points(self.run_case(*first, second, **settings)), 8)

    def test_a_nested_detector_keeps_its_role_in_the_assembly(self):
        """Catches a detector's entry ancestry replacing or creating an earlier crossing."""
        nested = replace(yard._thing("thing.nested-detector", ThingKind.FEATURE, (MOUTH,)), copies=Count(2))
        route = replace(PASSAGE, detector=yard.own(nested))
        nested_achievement = replace(LATE, test=replace(LATE.test, passage=route))
        nested_award = replace(SECOND, achievement=nested_achievement, competition=Blank.NOT_APPLICABLE)
        separate = replace(SEPARATE, test=replace(LATE.test, passage=PASSAGE))
        separate_award = replace(EXTRA, achievement=separate)
        entry = crossing(9)
        other_report = tick(11, crossing(11, LEFT, entry=entry))
        settings = {"awards": (nested_award, separate_award), "extra": (nested,)}
        reports = (
            (crossing(10, nested, entry=entry), [LATE.id], 8),
            (crossing(10, nested), [], 5),
            (crossing(10, nested, direction="REVERSE", entry=entry), [], 5),
        )
        for detector, credits, total in reports:
            with self.subTest(detector=detector):
                result = self.run_case(tick(9, entry), tick(10, detector), other_report, **settings)
                self.assertEqual(result["events"][1]["credited"], credits)
                self.assertEqual(result["events"][2]["credited"], [SEPARATE.id])
                self.assertEqual(self.points(result), total)
        detector = crossing(10, nested)
        counterfeit_entry = tick(11, crossing(11, LEFT, entry=detector))
        self.assertEqual(self.points(self.run_case(tick(10, detector), counterfeit_entry, **settings)), 0)

    def test_a_linked_detector_does_not_start_an_independent_passage(self):
        """Catches a linked report erasing its entry and then posing as an entry for another detector."""
        nested = replace(yard._thing("thing.nested-detector", ThingKind.FEATURE, (MOUTH,)), copies=Count(2))
        route = replace(PASSAGE, detector=yard.own(nested))
        linked_detector = replace(LATE, test=replace(LATE.test, passage=route))
        first = replace(SECOND, achievement=linked_detector, competition=Blank.NOT_APPLICABLE)
        next_route = replace(PASSAGE, entry=yard.own(nested))
        separate = replace(SEPARATE, test=replace(LATE.test, passage=next_route))
        second = replace(EXTRA, achievement=separate)
        entry = crossing(9)
        detector = crossing(10, nested, entry=entry)
        another = crossing(11, LEFT, entry=detector)
        result = self.run_case(tick(9, entry), tick(10, detector), tick(11, another),
                               awards=(first, second), extra=(nested,))
        self.assertEqual([event["credited"] for event in result["events"]], [[], [LATE.id], []])
        self.assertEqual(self.points(result), 3)

    def test_equal_priority_awards_leave_the_passage_undecided(self):
        """Catches a grouped tie settled by row order or given both awards."""
        tie = replace(FIRST, during=(yard.MAIN,), assessed=SECOND.assessed)
        a = crossing(9)
        frames = (tick(9, a), tick(10, crossing(10, LEFT, entry=a)))
        result = self.run_case(*frames, awards=(tie, SECOND))
        self.assertEqual(self.awarded(result), {})
        self.assertTrue(any(row["fact"] == "competition" for row in result["undecided"]))
        self.assertEqual(self.awarded(self.run_case(*frames, awards=(tie,))), {EARLY.id: 1})

    def test_grace_cannot_win_while_the_active_award_is_unresolved(self):
        """Catches grace payment when a higher-priority active award still needs a field-state witness."""
        state = yard._alliance("ach.target-is-active", decided_at=Instant(10))
        later = replace(LATE, test=replace(LATE.test, conditions=(InState(robot=Tested.ACTOR, state=state, holds=True),)))
        second = replace(SECOND, achievement=later)
        a = crossing(9)
        found = (tick(9, a), tick(10.5, crossing(10.5, LEFT, entry=a)))
        self.assertEqual(self.awarded(self.run_case(*found, awards=(FIRST, second))), {})
        for holds, wanted in ((True, LATE.id), (False, EARLY.id)):
            frame = found[-1] | {"states": [{"state": state.id, "holder": "BLUE", "holds": holds, "at": 10}]}
            self.assertEqual(self.awarded(self.run_case(found[0], frame, awards=(FIRST, second))), {wanted: 1})

    def test_legacy_alternate_places_remain_independent(self):
        """Catches an event whose old involves lists alternatives being recast as a compound requirement."""
        alternate = yard._event("ach.alternate", MOUTH)
        alternate = replace(alternate, test=replace(alternate.test, involves=(yard.ORB, yard.own(MOUTH),
                                                                             yard.own(COUNTER))))
        award = yard._sensed("award.alternate", alternate, 5, yard.MAIN)
        result = self.run_case(tick(12, yard.orb_event(12, field_key(MOUTH), piece="a")),
                               tick(13, yard.orb_event(13, field_key(COUNTER), piece="b")),
                               extra=(alternate, award))
        self.assertEqual(self.points(result), 10)

    def test_passage_stage_roles_gives_nested_detector_precedence_and_preserves_open_copies(self):
        """Catches ancestry helpers misclassifying a nested detector as an entry or inventing missing copies."""
        nested = replace(yard._thing("thing.nested-sensor", ThingKind.FEATURE, (MOUTH,)), copies=Count(2))
        nested_passage = PiecePassage(entry=yard.own(MOUTH), detector=yard.own(nested), within=GOAL)
        nested_ach = replace(LATE, id="ach.nested-passage",
                             test=replace(LATE.test, involves=(yard.ORB,), passage=nested_passage))
        nested_award = replace(SECOND, id="award.nested-passage", achievement=nested_ach)
        season = Season([*yard.ROWS, GOAL, MOUTH, COUNTER, LEFT, RIGHT, nested, FIRST, nested_award])

        # Nested detector inside ancestor entry must resolve as DETECTOR, matching referee precedence.
        det = passage_stage_roles(season, f"{nested.id} blue 1", geometry=None)
        self.assertEqual(det["stages"], [{
            "role": "DETECTOR", "assembly": GOAL.id,
            "assembly_key": f"{GOAL.id} blue 1", "assembly_copy_exists": True,
        }])

        # Entry itself resolves as ENTRY.
        ent = passage_stage_roles(season, f"{MOUTH.id} blue 1", geometry=None)
        self.assertEqual(ent["stages"], [{
            "role": "ENTRY", "assembly": GOAL.id,
            "assembly_key": f"{GOAL.id} blue 1", "assembly_copy_exists": True,
        }])

        # Non-passage thing returns no stages.
        other = passage_stage_roles(season, yard.LEDGE.id, geometry=None)
        self.assertEqual(other["stages"], [])

        # Unspecified assembly copy count keeps assembly_copy_exists as None (open evidence).
        open_goal = replace(GOAL, copies=Blank.NOT_STATED)
        open_season = swap(season, GOAL.id, copies=Blank.NOT_STATED)
        open_res = passage_stage_roles(open_season, f"{MOUTH.id} blue 1", geometry=None)
        self.assertIsNone(open_res["stages"][0]["assembly_copy_exists"])
