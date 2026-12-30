"""Support apart from contact (Touches.support), a pause ended by how long what started it holds
(Pause.ends_after_held), deemed occurrences in a match log (Happened.deemed_by), and an alliance state of the
other alliance (InState through Copy). Every expected answer is worked by hand from the invented example's X109,
X113, X119 and X142; each test has a control."""

import unittest
from dataclasses import replace
from fractions import Fraction

from game_model import *
from game_model.score import Happened, LogError, score
from game_model.timeline import Step, Timeline, follow
from game_model.typecheck import FieldError

from .helpers import NA, example, log, plus, without_gaps

A, O = Tested.ACTOR, Tested.OTHER_ROBOT
CONTACT, NOT_MOVED = ["begun_by.1"], ["conditions.1", "conditions.2"]
APART = ["pauses.1.on_any.1", *NOT_MOVED]


def line(ach, period, robot=None, deemed_by=None):
    return Happened(achievement=ach, period=period, robot=NA if robot is None else robot, count=1,
                    deemed_by=NA if deemed_by is None else deemed_by)


class Support_(unittest.TestCase):
    def setUp(self):
        self.stacked = example().get("ach.crate-stacked")

    def test_resting_on_is_support_and_contact_stays_the_default(self):
        """Catches a regression where resting on is support and contact stays the default no longer holds."""
        rests = self.stacked.test.conditions[0]
        self.assertIs(rests.support, Support.SOME)
        self.assertIs(replace(rests, support=Support.CONTACT).support, Support.CONTACT)  # control: a touch is enough

    def test_support_names_what_bears_the_weight(self):
        """Catches a regression where support names what bears the weight no longer holds."""
        rests = self.stacked.test.conditions[0]
        replace(rests, things=(), touching=False, support=Support.CONTACT)  # control: 'touches nothing' is fine
        with self.assertRaisesRegex(FieldError, "what bears the weight"):
            replace(rests, things=(), support=Support.ALL)


class HeldPause(unittest.TestCase):
    """X113's pin with its first pause ended by how long the robots stay apart (ends_after_held 4 s) instead of
    how long the pause lasts (the example's ends_after 4 s). By hand: apart 3-5 s, the PINNED robot drives back
    at 5 (the pause stays on: only the pinner resumes it), the pinner comes back at 9: the robots were apart only
    2 s, so the count resumes: 3 + 3 = 6 s by t=12, over 5 s at t=11."""

    def setUp(self):
        s = example()
        pin = s.get("ach.pin")
        held = replace(pin.test.pauses[0], ends_after=Unbounded.UNBOUNDED, ends_after_held=Duration(4))
        self.s = plus(s, replace(pin, id="ach.pin-held", test=replace(pin.test, pauses=(held,))))

    def follow(self, state, *steps, end):
        t = Timeline(state=state, end=Instant(end), steps=tuple(
            Step(at=Instant(Fraction(at)), holds=tuple(h), moved=tuple(m)) for at, h, m in steps))
        return [x for x in follow(self.s, t).splitlines() if x.startswith("Occurrences")][0]

    def test_the_separation_is_timed_not_the_pause(self):
        """Catches a regression where the separation is timed not the pause no longer holds."""
        steps = ((0, CONTACT + NOT_MOVED, [A]), (3, APART, [A]), (5, NOT_MOVED, [O]), (9, NOT_MOVED, [A]))
        self.assertEqual(self.follow("ach.pin-held", *steps, end=12), "Occurrences: 1 counted 6.0 s")
        self.assertEqual(self.follow("ach.pin", *steps, end=12),  # control: the pause's own length ends it at 7
                         "Occurrences: 1 counted 3.0 s")

    def test_a_long_separation_ends_it(self):
        """Catches a regression where a long separation ends it no longer holds."""
        steps = ((0, CONTACT + NOT_MOVED, [A]), (3, APART, [A]), (9, CONTACT + NOT_MOVED, [A]))
        self.assertEqual(self.follow("ach.pin-held", *steps, end=11), "Occurrences: 1 counted 3.0 s, 2 counted 2.0 s")


class Deemed(unittest.TestCase):
    """X109: the contacted robot is awarded the perch points (6) regardless. By hand: Red robot 2, never on its
    perch, deemed by req.perch-protection: Red 6 points."""

    def test_a_deemed_award_scores(self):
        """Catches a regression where a deemed award scores no longer holds."""
        s = without_gaps()
        got = score(s, log([], [line("ach.on-perch", "period.main", 2, "req.perch-protection")]))
        self.assertEqual(got.alliances[Alliance.RED].match_points, Points(6))
        with self.assertRaisesRegex(LogError, "deems no Award"):  # control: a rule with no such Deem
            score(s, log([], [line("ach.on-perch", "period.main", 2, "req.no-field-damage")]))
        with self.assertRaisesRegex(LogError, "deems no Award"):  # control: not the award's credit period
            score(s, log([], [line("ach.on-perch", "period.opening", 2, "req.perch-protection")]))

    def test_a_deemed_occurrence_needs_no_state(self):
        """Catches a regression where a deemed occurrence needs no state no longer holds."""
        s = without_gaps()
        rule = s.get("req.perch-protection")
        deem = replace(rule.consequences[0].effects[0], award=s.get("award.surged-crate"))
        s = plus(s, replace(rule, id="req.deems-surged", consequences=(replace(rule.consequences[0], effects=(deem,)),)))
        got = score(s, log([], [line("ach.surged-crate", "period.main", None, "req.deems-surged")]))
        self.assertEqual(got.alliances[Alliance.RED].match_points, Points(2))
        with self.assertRaisesRegex(LogError, "counts only while ach.surge"):  # control: not deemed, no surge
            score(s, log([], [line("ach.surged-crate", "period.main")]))


class OtherAlliance(unittest.TestCase):
    def test_an_alliance_state_of_the_other_alliance(self):
        """Catches a regression where an alliance state of the other alliance no longer holds."""
        surge = example().get("ach.surge")
        InState(robot=A, state=Copy(of=surge, side=Side.OPPONENT), holds=True)
        with self.assertRaisesRegex(FieldError, "tested one itself"):  # control: a robot's own state
            InState(robot=A, state=Copy(of=example().get("ach.on-perch"), side=Side.OPPONENT), holds=True)


class RuleLists(unittest.TestCase):
    """X118: 'every build rule (X110, X114, X115)'. rule_rows gathers the Limits and Requirements citing them,
    however nested (X114's motor rows sit in a tuple)."""

    def test_every_rule_of_a_prefix_nested_or_not(self):
        """Catches a regression where every rule of a prefix nested or not no longer holds."""
        import runpy
        from .helpers import EXAMPLE
        ns = runpy.run_path(str(EXAMPLE))
        ids = {r.id for r in rule_rows(ns, "X11")}
        self.assertTrue({"limit.mass", "req.motor-list", "limit.wire-gauge"} <= ids)
        self.assertNotIn("limit.height", ids)  # control: X108 does not start with X11
        self.assertTrue(all(isinstance(example().get(i), (Limit, Requirement)) for i in ids))
        self.assertEqual(rule_rows(ns, "Z"), ())  # control: no rule key starts so

    def test_a_row_is_listed_by_its_own_rule(self):
        """Catches a row whose own rule is another one, citing a listed rule only for its bound ('during play,
        see X110'), put on the list: it would take the build rules' cost. A row's own rule is its first numbered
        rule."""
        import runpy
        from .helpers import EXAMPLE
        ns = runpy.run_path(str(EXAMPLE))
        mass, height = ns["MASS"], example().get("limit.height")
        x108, x110 = height.sources[0], mass.sources[0]
        ns["IN_PLAY"] = replace(mass, id="limit.mass-in-play", sources=(x108, x110))
        ns["CITED"] = replace(mass, id="limit.mass-also-x108", sources=(x110, x108))
        ids = {r.id for r in rule_rows(ns, "X11")}
        self.assertNotIn("limit.mass-in-play", ids)
        self.assertIn("limit.mass-also-x108", ids)  # control: its own rule is X110
        self.assertIn("limit.mass-in-play", {r.id for r in rule_rows(ns, "X108")})  # control: listed by X108


if __name__ == "__main__":
    unittest.main()
