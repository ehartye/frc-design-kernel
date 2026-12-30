"""Robot design checks and the cost of breaking a rule."""

import unittest
from fractions import Fraction

from game_model import *
from game_model.comply import Claim, check_robot, cost

from .helpers import example, without_gaps


def by_rule(findings):
    return {f.rule: f for f in findings}


class RobotCheck(unittest.TestCase):
    def setUp(self):
        self.s = without_gaps()

    def test_tall_concept_all_match(self):
        """Catches a regression where tall concept all match no longer holds."""
        tall = Claim(subject="thing.robot", measure=Measure.HEIGHT, basis=Basis.MEASURED, value=Length(Fraction(27, 20)), when=())
        f = by_rule(check_robot(self.s, [tall]))
        self.assertEqual(f["limit.height"].status, "FAIL")
        self.assertEqual(f["limit.height"].margin, Length(Fraction(-3, 20)))
        self.assertEqual(f["limit.height-in-dock"].status, "PASS")
        self.assertEqual(f["limit.height-in-dock"].margin, Length(Fraction(1, 4)))
        self.assertEqual(f["limit.mass"].status, "CANNOT_TELL")
        self.assertEqual(f["req.perch-protection"].status, "NEEDS_JUDGMENT")

    def test_control_legal_concept(self):
        """Control: catches a check that fails to detect legal concept."""
        ok = [Claim(subject="thing.robot", measure=Measure.HEIGHT, basis=Basis.MEASURED, value=Length(1), when=()),
              Claim(subject="thing.robot", measure=Measure.MASS, basis=Basis.MEASURED, value=Mass(40), when=("INSPECTION",),
                    excludes=("thing.battery",))]
        f = by_rule(check_robot(self.s, ok))
        self.assertEqual({f[k].status for k in ("limit.height", "limit.height-in-dock", "limit.mass")}, {"PASS"})

    def test_a_limit_on_parts_in_a_state_is_a_robot_rule(self):
        # 'the maker's wire on the lowest breaker may be 14 AWG': a Limit whose subject is a part state
        """Catches a regression where a limit on parts in a state is a robot rule no longer holds."""
        wire = self.s.get("limit.wire-gauge")
        state = self.s.get("ach.maker-wire-smallest-breaker")
        own = Limit(**{f: getattr(wire, f) for f in wire.__dataclass_fields__} | {
            "id": "limit.maker-wire", "subject": state, "per": (Per.EACH_ITEM,), "most": WireGauge(14),
            "excludes": (), "conditions": ()})
        claim = Claim(subject=state.id, measure=Measure.WIRE_GAUGE, basis=Basis.MEASURED, value=WireGauge(16), when=())
        f = by_rule(check_robot(Season(list(self.s) + [own]), [claim]))
        self.assertEqual(f["limit.maker-wire"].status, "FAIL")  # judged, not skipped
        self.assertNotIn("ach.maker-wire-smallest-breaker", f)  # control: the state itself is no rule

    def test_claim_at_other_times_does_not_apply(self):
        """Catches a regression where claim at other times does not apply no longer holds."""
        later = Claim(subject="thing.robot", measure=Measure.MASS, basis=Basis.MEASURED, value=Mass(60), when=("MATCH_START",))
        self.assertEqual(by_rule(check_robot(self.s, [later]))["limit.mass"].status, "CANNOT_TELL")

    def test_every_robot_rule_once(self):
        """Catches a regression where every robot rule once no longer holds."""
        f = check_robot(self.s, [])
        self.assertEqual(len(f), len({x.rule for x in f}))
        self.assertEqual({x.rule for x in f}, {"limit.height", "limit.height-in-dock", "limit.mass",
                                               "req.perch-protection", "req.start-position", "req.no-ram",
                                               "req.no-forcing", "req.motor-list",
                                               "limit.motor-count", "limit.wire-gauge",
                                               "limit.battery-voltage", "limit.pad-thickness",
                                               "limit.controller-firmware", "req.leave-starting-crates",
                                               "req.no-eject", "req.opening-dock-crates", "req.no-field-damage",
                                               "req.leave-opponent-stacks", "limit.loaded-times", "req.no-grab-posts"})
        self.assertNotIn("req.driver-stays", {x.rule for x in f})  # control: a rule for people

    def test_a_rule_met_either_way(self):
        """Catches a regression where a rule met either way no longer holds."""
        def pad(basis, inches):
            return Claim(subject="thing.bumper-pad", measure=Measure.THICKNESS, basis=basis,
                         value=Length(inches, "in"), when=())
        sold, odd = pad(Basis.STATED_BY_MAKER, 2), pad(Basis.STATED_BY_MAKER, Fraction(5, 2))
        thin, ok = pad(Basis.MEASURED, Fraction(3, 2)), pad(Basis.MEASURED, Fraction(15, 8))
        status = lambda *c: by_rule(check_robot(self.s, list(c)))["limit.pad-thickness"].status
        self.assertEqual(status(sold), "PASS")
        self.assertEqual(status(odd, ok), "PASS")       # sold at an odd size, but it measures inside the range
        self.assertEqual(status(odd), "CANNOT_TELL")    # the measured way is still open
        self.assertEqual(status(odd, thin), "FAIL")     # control: both ways have claims and both fail

    def test_tolerance_widens_the_measured_bounds(self):
        """Catches a regression where tolerance widens the measured bounds no longer holds."""
        from .helpers import swap
        s = swap(self.s, "limit.height", tolerance=Length(2, "cm"))
        claim = lambda m: [Claim(subject="thing.robot", measure=Measure.HEIGHT, basis=Basis.MEASURED,
                                 value=Length(m, "cm"), when=())]
        self.assertEqual(by_rule(check_robot(s, claim(121)))["limit.height"].status, "PASS")
        self.assertEqual(by_rule(check_robot(s, claim(121)))["limit.height"].margin, Length(1, "cm"))
        self.assertEqual(by_rule(check_robot(s, claim(123)))["limit.height"].status, "FAIL")
        self.assertEqual(by_rule(check_robot(self.s, claim(121)))["limit.height"].status, "FAIL")  # control

    def test_rule_held_only_at_some_events(self):
        """Catches a regression where rule held only at some events no longer holds."""
        from .helpers import swap
        champs = self.s.get("event.championship")
        s = swap(self.s, "limit.mass", events=(champs,))
        heavy = [Claim(subject="thing.robot", measure=Measure.MASS, basis=Basis.MEASURED, value=Mass(60),
                       when=("INSPECTION",), excludes=("thing.battery",))]
        other = (s.get("event.other"),)
        self.assertEqual(by_rule(check_robot(s, heavy, other))["limit.mass"].status, "DOES_NOT_APPLY")
        self.assertEqual(by_rule(check_robot(s, heavy, (s.get("event.championship"),)))["limit.mass"].status, "FAIL")
        f = by_rule(check_robot(s, heavy))["limit.mass"]  # control: no event given, judged and marked
        self.assertEqual(f.status, "FAIL")
        self.assertIn("only at event.championship", f.detail)

    def test_version_or_later(self):
        """Catches a regression where version or later no longer holds."""
        def fw(*parts):
            return Claim(subject="thing.controller", measure=Measure.VERSION, basis=Basis.MEASURED,
                         value=Version(*parts), when=())
        status = lambda c: by_rule(check_robot(self.s, [c]))["limit.controller-firmware"]
        self.assertEqual(status(fw(4, 2)).status, "PASS")  # control: exactly the stated version
        self.assertEqual(status(fw(4, 10)).status, "PASS")  # 4.10 is later than 4.2: numbers, not text
        self.assertEqual(status(fw(4, 1, 9)).status, "FAIL")
        self.assertIsNone(status(fw(5)).margin)  # versions compare but give no margin

    def test_allowed_numbers_are_ways_to_obey(self):
        # "only ports 1100-1110 or 5000": one Limit, or_meets a Bound per other range
        """Catches a regression where allowed numbers are ways to obey no longer holds."""
        link = self.s.get("thing.controller")
        rule = Limit(id="limit.ports", label="allowed ports", sources=(self.s.get("src.x114"),), subject=link,
                     measure=Measure.ID_NUMBER, basis=Basis.SETTING, per=(Per.EACH_ITEM,), least=IdNumber(1100),
                     most=IdNumber(1110), edges=Edges.ALLOWED,
                     or_meets=(Bound(basis=Basis.SETTING, least=IdNumber(5000), most=IdNumber(5000),
                                     edges=Edges.ALLOWED),),
                     reference=Blank.NOT_APPLICABLE, excludes=(), when=(Stage.INSPECTION,), conditions=(),
                     judged_by=Judge.INSPECTORS, allowance=(), consequences=())
        s = Season(list(self.s) + [rule])

        def port(n):
            return Claim(subject="thing.controller", measure=Measure.ID_NUMBER, basis=Basis.SETTING,
                         value=IdNumber(n), when=())
        status = lambda c: by_rule(check_robot(s, [c]))["limit.ports"]
        self.assertEqual(status(port(5000)).status, "PASS")
        self.assertEqual(status(port(1105)).status, "PASS")
        self.assertEqual(status(port(1200)).status, "FAIL")  # control
        self.assertIsNone(status(port(1105)).margin)

    def test_claim_measured_another_way_never_meets_the_rule(self):
        # a height above the floor must not be checked against a rule measured from a bar
        """Catches a regression where claim measured another way never meets the rule no longer holds."""
        bar = self.s.get("thing.perch")
        rule = Limit(id="limit.under-bar", label="t", sources=(self.s.get("src.x108"),),
                     subject=self.s.get("thing.bumpers"), measure=Measure.TOP_ABOVE, basis=Basis.MEASURED,
                     per=(Per.EACH_ITEM,), least=Unbounded.UNBOUNDED, most=Length(0), edges=Edges.ALLOWED, or_meets=(),
                     reference=Copy(of=bar, side=Side.OWN), excludes=(), when=(Stage.WHOLE_MATCH,), conditions=(), judged_by=Judge.OFFICIALS,
                     allowance=(), consequences=())
        s = Season(list(self.s) + [rule])
        floor = Claim(subject="thing.bumpers", measure=Measure.TOP_ABOVE, basis=Basis.MEASURED,
                      value=Length(7, "in"), when=(), reference="FLAT_FLOOR")
        self.assertEqual(by_rule(check_robot(s, [floor]))["limit.under-bar"].status, "CANNOT_TELL")
        below = Claim(subject="thing.bumpers", measure=Measure.TOP_ABOVE, basis=Basis.MEASURED,
                      value=Length(-2, "in"), when=(), reference="thing.perch:OWN")
        self.assertEqual(by_rule(check_robot(s, [below]))["limit.under-bar"].status, "PASS")  # control

    def test_measured_condition_decides_whether_a_rule_applies(self):
        """Catches a regression where measured condition decides whether a rule applies no longer holds."""
        def wire(gauge, copy="", excludes=("ach.maker-wire-smallest-breaker",)):
            return Claim(subject="thing.wire", measure=Measure.WIRE_GAUGE, basis=Basis.MEASURED,
                         value=WireGauge(gauge), when=(), per=("EACH_ITEM", "thing.circuit"), copy=copy,
                         excludes=excludes)

        def breaker(amps, copy=""):
            return Claim(subject="thing.breaker", measure=Measure.CURRENT, basis=Basis.STATED_BY_MAKER,
                         value=Current(amps), when=(), per=("thing.circuit",), copy=copy)
        status = lambda *c: by_rule(check_robot(self.s, list(c)))["limit.wire-gauge"].status
        self.assertEqual(status(wire(14)), "CANNOT_TELL")
        self.assertEqual(status(wire(14), breaker(20)), "DOES_NOT_APPLY")
        self.assertEqual(status(wire(10), breaker(40)), "PASS")  # control
        # worst cases with no copy named: the thin wire may sit on the small breaker's circuit
        self.assertEqual(status(wire(14), breaker(40)), "CANNOT_TELL")
        # copy by copy: a thin wire on a 20 A circuit and a thick one on a 40 A circuit obey the rule
        self.assertEqual(status(wire(14, "a"), breaker(20, "a"), wire(10, "b"), breaker(40, "b")), "PASS")
        self.assertEqual(status(wire(14, "a"), breaker(40, "a"), wire(10, "b"), breaker(20, "b")), "FAIL")
        self.assertEqual(status(wire(14, "a"), breaker(20, "a")), "DOES_NOT_APPLY")
        unrelated = Claim(subject="thing.breaker", measure=Measure.CURRENT, basis=Basis.STATED_BY_MAKER,
                          value=Current(40), when=())  # control: measured per item, not per circuit, so not this one
        self.assertEqual(status(wire(14), unrelated), "CANNOT_TELL")
        self.assertIn("copy by copy", by_rule(check_robot(self.s, [wire(14, "a"), breaker(40, "a")]))[
            "limit.wire-gauge"].detail)
        # a part state the Limit leaves out is part of how it measures: a claim that does not leave it out
        # is about another amount, and the finding names what to leave out
        bare = by_rule(check_robot(self.s, [wire(14, "a", ()), breaker(40, "a")]))["limit.wire-gauge"]
        self.assertEqual(bare.status, "CANNOT_TELL")
        self.assertIn("ach.maker-wire-smallest-breaker", bare.detail)

    def test_maker_stated_value_is_not_the_measured_one(self):
        """Catches a regression where maker stated value is not the measured one no longer holds."""
        charged = Claim(subject="thing.battery", measure=Measure.VOLTAGE, basis=Basis.MEASURED,
                        value=Voltage(Fraction(127, 10)), when=())
        label = Claim(subject="thing.battery", measure=Measure.VOLTAGE, basis=Basis.STATED_BY_MAKER,
                      value=Voltage(12), when=())
        self.assertEqual(by_rule(check_robot(self.s, [charged]))["limit.battery-voltage"].status, "CANNOT_TELL")
        self.assertEqual(by_rule(check_robot(self.s, [label]))["limit.battery-voltage"].status, "PASS")
        wrong = Claim(subject="thing.battery", measure=Measure.VOLTAGE, basis=Basis.STATED_BY_MAKER,
                      value=Voltage(24), when=())
        self.assertEqual(by_rule(check_robot(self.s, [wrong]))["limit.battery-voltage"].status, "FAIL")  # control

    def test_limit_on_a_group(self):
        """Catches a regression where limit on a group no longer holds."""
        five = Claim(subject="thing.allowed-motors", measure=Measure.COUNT, basis=Basis.MEASURED, value=Count(5),
                     when=("INSPECTION",), per=("EACH_ROBOT",))
        self.assertEqual(by_rule(check_robot(self.s, [five]))["limit.motor-count"].status, "FAIL")
        each = Claim(subject="thing.allowed-motors", measure=Measure.COUNT, basis=Basis.MEASURED, value=Count(5),
                     when=("INSPECTION",))  # control: a count per item is not a count per robot
        self.assertEqual(by_rule(check_robot(self.s, [each]))["limit.motor-count"].status, "CANNOT_TELL")

    def test_gap_touched_rule_is_incomplete(self):
        """Catches a regression where gap touched rule is incomplete no longer holds."""
        s = example()
        gap = Gap(id="gap.mass", label="mass", sources=(s.get("src.x110"),), touches=(s.get("limit.mass"),),
                  missing="mass of a part that comes and goes")
        f = by_rule(check_robot(Season(list(s) + [gap]), []))
        self.assertEqual(f["limit.mass"].status, "INCOMPLETE")


class Cost(unittest.TestCase):
    def setUp(self):
        self.s = without_gaps()

    def test_tiers_replace(self):
        """Catches a regression where tiers replace no longer holds."""
        height = self.s.get("limit.height")
        self.assertEqual(cost(self.s, height).opponent_points, Points(3))
        self.assertEqual(cost(self.s, height, {Trigger.REPEATED}).opponent_points, Points(7))
        self.assertEqual(cost(self.s, height, {Trigger.REPEATED}).tiers, [1])

    def test_add_tier_stacks_only_when_its_stated_condition_holds(self):
        """Catches a regression where add tier stacks only when its stated condition holds no longer holds."""
        height = self.s.get("limit.height")
        self.assertNotIn("ach.on-perch", " ".join(cost(self.s, height, {Trigger.REPEATED}).lines))  # control
        c = cost(self.s, height, {Trigger.REPEATED}, stated={2})
        self.assertEqual(c.tiers, [1, 2])
        self.assertEqual(c.opponent_points, Points(7))
        self.assertIn("loses every occurrence in the match of ach.on-perch", " ".join(c.lines))

    def test_a_cost_at_the_officials_choice_is_given_only_when_chosen(self):
        # X118: "may give a warning card to a robot that breaks any rule again" (tier 3, after the rule's own 0-2)
        """Catches a regression where a cost at the officials choice is given only when chosen no longer holds."""
        height = self.s.get("limit.height")
        self.assertEqual(cost(self.s, height, {Trigger.REPEATED}).tiers, [1])  # repeated, but no card chosen
        chosen = cost(self.s, height, {Trigger.REPEATED}, stated={3})
        self.assertEqual(chosen.tiers, [1, 3])
        self.assertIn("warning card", " ".join(chosen.lines))
        self.assertEqual(cost(self.s, height, stated={3}).tiers, [0])  # control: chosen, but not repeated

    def test_repeat_over_time_and_per_item(self):
        """Catches a regression where repeat over time and per item no longer holds."""
        src, minor = self.s.get("src.x108"), self.s.get("pen.minor")
        robot = self.s.get("thing.robot")
        rule = Requirement(id="req.t", label="t", sources=(src,), actor=robot, must=Must.MUST_NOT, involves=(), excludes=(),
                           demands=(), when=(Stage.WHOLE_MATCH,), conditions=(), judged_by=Judge.OFFICIALS,
                           allowance=(),
                           consequences=(Tier(when=(), applies_if=(), stated="", combine=Combine.REPLACE, effects=(
                               Sanction(penalty=minor, times=Times.ONCE, whom=Whom.VIOLATING_ROBOT),
                               Sanction(penalty=minor, times=Every(interval=Duration(5)), whom=Whom.VIOLATING_ROBOT),
                               Sanction(penalty=minor, times=Times.PER_ITEM, whom=Whom.VIOLATING_ROBOT))),))
        c = cost(self.s, rule, items=2, seconds=Duration(15))
        self.assertEqual(c.opponent_points, Points(3 * (1 + 3 + 2)))

    def test_triggers_are_alternatives_and_times_pick_tiers(self):
        """Catches a regression where triggers are alternatives and times pick tiers no longer holds."""
        src, minor, major = self.s.get("src.x108"), self.s.get("pen.minor"), self.s.get("pen.major")
        give = lambda p: Sanction(penalty=p, times=Times.ONCE, whom=Whom.VIOLATING_ROBOT)
        main = self.s.get("period.main")
        rule = Requirement(id="req.t", label="t", sources=(src,), actor=self.s.get("thing.robot"), must=Must.MUST_NOT,
                           involves=(), excludes=(), demands=(), when=(Stage.WHOLE_MATCH,), conditions=(),
                           judged_by=Judge.OFFICIALS, allowance=(), consequences=(
                               Tier(when=(Stage.WHOLE_MATCH,), applies_if=(), stated="", combine=Combine.REPLACE,
                                    effects=(give(minor),)),
                               Tier(when=(main,), applies_if=(Trigger.REPEATED, Trigger.CONTINUOUS), stated="",
                                    combine=Combine.ADD, effects=(give(major),))))
        self.assertEqual(cost(self.s, rule, at=(Stage.WHOLE_MATCH,)).tiers, [0])
        self.assertEqual(cost(self.s, rule, {Trigger.CONTINUOUS}, at=(main,)).tiers, [0, 1])
        self.assertEqual(cost(self.s, rule, {Trigger.REPEATED}, at=(main,)).opponent_points, Points(10))
        self.assertEqual(cost(self.s, rule, {Trigger.EGREGIOUS}, at=(main,)).tiers, [0])  # control: neither trigger
        self.assertEqual(cost(self.s, rule, {Trigger.REPEATED}).tiers, [])  # control: no time given

    def test_typed_tier_conditions_hold_only_when_the_caller_says(self):
        """Catches a regression where typed tier conditions hold only when the caller says no longer holds."""
        src, minor, major = self.s.get("src.x108"), self.s.get("pen.minor"), self.s.get("pen.major")
        robot = self.s.get("thing.robot")
        give = lambda p: Sanction(penalty=p, times=Times.ONCE, whom=Whom.VIOLATING_ROBOT)
        contact = Touches(robot=Tested.ACTOR, part=robot, things=(Copy(of=robot, side=Side.OPPONENT),), excludes=(),
                          via=(), within=(), touching=True)
        rule = Requirement(id="req.t", label="t", sources=(src,), actor=robot, must=Must.MUST_NOT, involves=(),
                           excludes=(), demands=(), when=(Stage.WHOLE_MATCH,), conditions=(),
                           judged_by=Judge.OFFICIALS, allowance=(), consequences=(
                               Tier(when=(), applies_if=(), stated="", combine=Combine.REPLACE, effects=(give(minor),)),
                               Tier(when=(), applies_if=(contact,), stated="", combine=Combine.REPLACE,
                                    effects=(give(major),))))
        self.assertEqual(cost(self.s, rule, stated={1}).opponent_points, Points(7))  # contact: major instead
        self.assertEqual(cost(self.s, rule).opponent_points, Points(3))  # control: not said to hold
        self.assertEqual(cost(self.s, rule, {Trigger.EGREGIOUS}).tiers, [0])  # control: a trigger is not it

    def test_scoring_effects_are_listed(self):
        """Catches a regression where scoring effects are listed no longer holds."""
        c = cost(self.s, self.s.get("req.perch-protection"))
        self.assertIn("award.on-perch", " ".join(c.lines))
        self.assertIn("no Cancel takes it away", " ".join(c.lines))
        self.assertIn("at the violation: receiver thing.robot touches thing.perch", " ".join(c.lines))

    def test_cancel_says_which_occurrences(self):
        """Catches a regression where cancel says which occurrences no longer holds."""
        perch = self.s.get("ach.on-perch")
        lines = {}
        for which in CancelScope:
            rule = Requirement(**{**{f: getattr(self.s.get("req.no-ram"), f) for f in Requirement.__dataclass_fields__},
                                  "consequences": (Tier(when=(), applies_if=(), stated="", combine=Combine.ADD, effects=(
                                      Cancel(achievements=(perch,), whom=Whom.VIOLATING_ROBOT, which=which),)),)})
            lines[which] = " ".join(cost(self.s, rule).lines)
        self.assertIn("from the violation on", lines[CancelScope.FROM_VIOLATION])
        self.assertIn("in the match", lines[CancelScope.WHOLE_MATCH])
        self.assertIn("this violation produced", lines[CancelScope.RESULTING])  # control: each reads differently

    def test_exclusive_rules_and_waivers_are_named(self):
        """Catches a regression where exclusive rules and waivers are named no longer holds."""
        self.assertIn("only the costliest", " ".join(cost(self.s, self.s.get("req.no-ram")).lines))
        self.assertNotIn("only the costliest", " ".join(cost(self.s, self.s.get("req.no-forcing")).lines))  # control
        self.assertIn("cost nothing", " ".join(cost(self.s, self.s.get("req.no-forcing")).lines))

    def test_further_threshold_on_the_same_amount_is_named(self):
        """Catches a regression where further threshold on the same amount is named no longer holds."""
        pin = self.s.get("limit.pin-time")
        long_pin = Limit(**{**{f: getattr(pin, f) for f in pin.__dataclass_fields__},
                            "id": "limit.long-pin", "most": Duration(20)})
        s = Season(list(self.s) + [long_pin])
        self.assertIn("also bounded by limit.long-pin", " ".join(cost(s, s.get("limit.pin-time")).lines))
        self.assertIn("also bounded by limit.pin-time", " ".join(cost(s, s.get("limit.long-pin")).lines))
        # control: complementary Limits ("1.2 m, or 1.6 m in the dock") never apply together
        self.assertNotIn("also bounded", " ".join(cost(s, s.get("limit.height")).lines))

    def test_rule_without_cost(self):
        """Catches a regression where rule without cost no longer holds."""
        self.assertEqual(cost(self.s, self.s.get("limit.mass")).tiers, [])

    def test_cost_on_rules_adds_to_each_rule(self):
        """Catches a regression where cost on rules adds to each rule no longer holds."""
        mass, height = self.s.get("limit.mass"), self.s.get("limit.height")
        held = cost(self.s, mass, at=(Stage.MATCH_START,))
        self.assertEqual(held.tiers, [1])  # tier 0 is the any-rule card; 1 and 2 the robot-rule tiers
        self.assertIn("match held", " ".join(held.lines))
        self.assertEqual(cost(self.s, mass, {Trigger.NOT_QUICK_FIX}, at=(Stage.MATCH_START,)).tiers, [2])
        # the card for any later violation stacks on a rule's own escalation, only when the caller states it
        self.assertEqual(cost(self.s, height, {Trigger.REPEATED}).tiers, [1])  # control
        card = cost(self.s, height, {Trigger.REPEATED}, stated={3})
        self.assertEqual((card.tiers, card.opponent_points), ([1, 3], Points(7)))
        self.assertIn("under cost.later-violation-card", " ".join(card.lines))
        # a rule the robot-rule cost does not list never gets its tiers: only its own plain cost
        self.assertEqual(cost(self.s, height, {Trigger.NOT_QUICK_FIX}, at=(Stage.MATCH_START,)).tiers, [0])
        self.assertNotIn("disabled", " ".join(cost(self.s, height, {Trigger.NOT_QUICK_FIX},
                                                   at=(Stage.MATCH_START,)).lines))

    def test_items_over_a_count_limit(self):
        """Catches a regression where items over a count limit no longer holds."""
        crate, src, minor = self.s.get("piece.crate"), self.s.get("src.x108"), self.s.get("pen.minor")
        hold = Limit(id="limit.hold", label="t", sources=(src,), subject=Copy(of=self.s.get("ach.crate-controlled"), side=Side.ANY),
                     measure=Measure.COUNT, basis=Basis.MEASURED, per=(Per.EACH_ROBOT,), least=Unbounded.UNBOUNDED,
                     most=Count(1), edges=Edges.ALLOWED, or_meets=(), reference=Blank.NOT_APPLICABLE, excludes=(),
                     when=(Stage.WHOLE_MATCH,), conditions=(), judged_by=Judge.OFFICIALS, allowance=(),
                     consequences=(Tier(when=(), applies_if=(), stated="", combine=Combine.REPLACE, effects=(
                         Sanction(penalty=minor, times=Times.PER_ITEM_OVER_LIMIT, whom=Whom.VIOLATING_ROBOT),)),))
        s = Season(list(self.s) + [hold])
        self.assertEqual(cost(s, hold, items=3).opponent_points, Points(6))  # 2 over the limit of 1
        self.assertEqual(cost(s, hold, items=3, over=1).opponent_points, Points(3))  # control: --over wins

    def test_gap_touched_rule_gives_no_number(self):
        """Catches a regression where gap touched rule gives no number no longer holds."""
        s = example()
        gap = Gap(id="gap.h", label="h", sources=(s.get("src.x108"),), touches=(s.get("limit.height"),),
                  missing="something about height")
        g = Season(list(s) + [gap])
        self.assertIsNone(cost(g, g.get("limit.height")).opponent_points)
        self.assertEqual(cost(s, s.get("limit.height")).opponent_points, Points(3))  # control

    def test_repeated_if_options_all_count(self):
        """Catches a regression where repeated if options all count no longer holds."""
        from game_model.cli import run
        once = run(["cost", "example", "limit.height", "--if", "REPEATED", "--stated", "2"])
        split = run(["cost", "example", "limit.height", "--if", "REPEATED", "--if", "EGREGIOUS", "--stated", "2"])
        self.assertIn("tiers applied: 1, 2", once)
        self.assertIn("tiers applied: 1, 2", split)  # the first --if is kept


if __name__ == "__main__":
    unittest.main()
