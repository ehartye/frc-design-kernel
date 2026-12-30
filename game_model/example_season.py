"""An invented example game, written as a season file. Copy its patterns; it is not a real game.

Rule book of the example (its "manual"):
  X101 In CRATE DASH, two alliances of three robots. Opening: 0-20 s, robots autonomous. Main: 20-120 s, drivers.
       The closing window is the final 20 s of Main.
  X102 (a section describing the field) Each alliance owns one bin and one perch. A dock zone (infinitely tall, tape included) surrounds each perch.
       Seen from above, the bin's center is 1.5 m from the near edge of the perch. The field is 16 m by 8 m.
  X103 A crate is a rigid cube, 300 mm +/- 5 mm on a side. Each alliance has 12; each robot may preload 1;
       the rest start in the opposing alliance's dock.
  X104 A crate entering an alliance's bin earns that alliance 5 points in Opening, 3 in Main; at most 60 per match.
  X105 A robot that has left its start zone at any point in Opening earns 2 points. A robot on its perch at 122 s,
       touching only its perch (the perch's posts only via its bumpers), crates, other robots that are themselves on
       their perch, and a partner pushed in violation of X109, earns 6 points, plus 1 point for each full 10 cm its
       bumpers are above the perch. At most 2 robots per alliance earn perch points. (The model cannot express
       points that grow with a measured amount.)
  X106 10 crates in the bin earn 1 ranking point; 8 are enough if 3 went in during Opening ("early start").
       At championship events these numbers are 12 and 10.
  X107 12 or more perch points earn 1 ranking point. A win earns 2 ranking points, a tie 1. If both alliances
       put at least 5 crates in their bins, every team earns 1 assist credit (not a match or ranking point).
  X108 A minor penalty gives the opponent 3 points; a major, 7. A robot may be at most 1.2 m tall, or 1.6 m with
       any part of its bumpers in its own dock. Violation: minor. If repeated, major. If the violation lets the
       robot reach its perch, it is not eligible for perch points.
  X109 During the closing window a robot may not touch, directly or through a crate, an opponent robot that is
       touching its perch. Violation: the contacted robot, and any robots touching their perch when the
       violation occurred, are awarded the perch points, regardless of their eligibility.
  X110 Robot mass at most 50 kg, battery excluded. Checked at inspection. Battery: nominal voltage 12 V.
  X111 A crate that enters a bin without ever touching the floor earns 1 more point. During Opening a robot
       may not touch an opponent's crate that is still in its starting place (minor per crate).
  X112 Each robot starts the match entirely inside its own start zone.
  X113 A robot pins an opponent while it keeps that robot from moving by contact, directly or through a crate.
       A robot may not ram a pinned opponent (major), nor pin an opponent for more than 5 s (minor); it must then
       wait 3 s before pinning the same robot again. The pin count pauses once the two robots are 2 m apart from
       each other, until the pinning robot moves back within 2 m; the pin ends if that pause lasts more than 4 s.
       The count also pauses while either has moved 2 m from where the pin began. A pin ends for good once the
       pinning robot is itself pinned. If one action breaks both, only the costlier is given. A robot may not
       force an opponent to break a rule (minor); the forced violation costs nothing.
  X114 Only motor kinds M1 and M2 are allowed, at most 4 per robot. A wire on a circuit whose breaker is rated
       over 20 A must be 12 AWG or larger; wires a motor's maker fitted need not, while their breaker is the
       lowest the motor runs on. The controller runs firmware 4.2 or later.
  X115 A bumper pad is either sold as 2 in. thick, or measures 1 3/4 in. to 2 1/4 in. thick.
  X116 Each alliance has 3 drivers. A driver may not contact anything outside their station (minor), except
       for momentary and inconsequential contact, or for safety.
  X117 A robot may not cause an opponent's crate to leave the field (minor per crate). During Opening, a robot may
       not touch any crate inside the opposing dock. A robot may not damage the field (major), nor grab a perch's
       posts (minor).
  X118 The head official may give a warning card to a robot that breaks any rule again. At match setup a robot
       must still meet every build rule (X110, X114, X115): the match is held until it does; if that is not a
       quick fix, the robot is disabled.
  X119 Once in Main, a driver may start a surge: it lasts 8 s, or until 3 crates enter the alliance's bin,
       whichever comes first. A crate entering the bin while its alliance surges earns 2 more points; crates
       entering up to 2 s after the surge ends still count as surged. Starting a surge needs 2 crates stored in
       the alliance's vault and uses them; the vault stores at most 2 at a time, and crates put in it during a
       surge are not stored.
  X142 Before the match each alliance sets its perch high or low. A robot on its perch at 122 s while that perch
       is set high earns 4 more points. A crate is stacked if it rests on another crate and is not still in its
       starting place; a robot may not touch an opponent's stacked crate. A crate is controlled by a robot when
       it touches that robot and nothing else but the floor. A robot controlling 2 or more crates at once may do
       so at most 3 times per match (minor).
  X143 A driver may press the alliance's call button in the first 30 s of Main. If both alliances press it in
       that time, every team earns 1 more assist credit.
  X144 A team's second warning card in a match, from any rules, is given as a disqualifying card; in playoff
       matches cards count for the whole alliance. Each bin has three shelves: 4 crates on each shelf earn 1
       ranking point (2 such shelves are enough after an early start).
  X145 Each alliance's rack has 7 slots in a row. Three neighbouring slots each holding a crate make a chain,
       worth 4 points at the end of the match; a crate counts in one chain only, and chains are counted to give
       the most.
"""

import hashlib
import re

from game_model import *

BOOK = Document(id="doc.book", label="Example rule book", kind=DocKind.MANUAL, version="1", issued=date(2000, 1, 1),
                location="game_model/example_season.py", sha256=hashlib.sha256(__doc__.encode()).hexdigest())
from game_model.example_season_base import *

# ---- penalties and rules. Tiers: the plain cost first; REPLACE escalates; ADD stacks on top.
MINOR, MAJOR = (Penalty(id=f"pen.{n}", label=n, term=n, sources=(X108,), points_to_opponent=Points(p),
                        effect=PenaltyEffect.POINTS_TO_OPPONENT) for n, p in (("minor", 3), ("major", 7)))

def give(penalty: Penalty) -> Sanction:
    return Sanction(penalty=penalty, times=Times.ONCE, whom=Whom.VIOLATING_ROBOT)

def tier(*effects, if_any=(), at=(), stated="", combine=Combine.REPLACE, choice=False) -> Tier:
    return Tier(when=tuple(at), applies_if=tuple(if_any), stated=stated, combine=combine, effects=tuple(effects),
                officials_choose=choice)

# "If the violation lets the robot reach its perch": a fact about the violation, so a typed alternative (Causes,
# as a Requirement would demand it), not words. `cost --holds 2` says it held. Words (OTHER_STATED) only when no
# contact, place, state or effect can say it.
HEIGHT_COST = (tier(give(MINOR)), tier(give(MAJOR), if_any=(Trigger.REPEATED,)),
               tier(Cancel(achievements=(ON_PERCH,), whom=Whom.VIOLATING_ROBOT, which=CancelScope.WHOLE_MATCH),
                    if_any=(Causes(change=own(ON_PERCH), within=(), prevents=False),), combine=Combine.ADD))
# "1.2 m, or 1.6 m with bumpers in its own dock": two Limits whose conditions are complements.
LOW, TALL = (Limit(id=i, label="height", sources=(X108,), subject=ROBOT, measure=Measure.HEIGHT, basis=Basis.MEASURED,
                   per=(Per.EACH_ITEM,), least=Unbounded.UNBOUNDED, most=most, edges=Edges.ALLOWED, or_meets=(),
                   reference=Blank.NOT_APPLICABLE, excludes=(), when=(OPENING, MAIN),
                   conditions=(InZone(robot=Tested.ACTOR, part=BUMPERS, test=where, zones=(own(DOCK),)),),
                   judged_by=Judge.OFFICIALS, allowance=(), consequences=HEIGHT_COST)
             for i, most, where in (("limit.height", Length(Fraction(6, 5)), ZoneTest.NOT_IN),
                                    ("limit.height-in-dock", Length(Fraction(8, 5)), ZoneTest.PARTLY_IN)))
# "directly or through a crate": `via`. Deem, Cancel and Waive sit in ADD tiers of their own.
NO_TOUCH = Requirement(id="req.perch-protection", label="perch protection", sources=(X109,), actor=ROBOT,
                       must=Must.MUST_NOT, involves=(opponent(ROBOT), opponent(PERCH)), excludes=(),
                       demands=(touches(Tested.ACTOR, ROBOT, (opponent(ROBOT),), via=(any_copy(CRATE),)),),
                       when=(CLOSING,), conditions=(touches(Tested.OTHER_ROBOT, ROBOT, (own(PERCH),)),),
                       judged_by=Judge.OFFICIALS, allowance=(),
                       # "the contacted robot, and any robots touching their perch when the violation occurred":
                       # one Deem per group; the second tests each receiving robot at that moment.
                       consequences=(tier(Deem(award=PERCH_AWARD, whom=Whom.AFFECTED_OPPONENT_ROBOTS,
                                               among=Blank.NOT_APPLICABLE, at_violation=(), regardless=True),
                                          Deem(award=PERCH_AWARD, whom=Whom.OPPONENT_ALLIANCE, among=Blank.NOT_APPLICABLE,
                                               at_violation=(touches(Tested.RECEIVER, ROBOT, (own(PERCH),)),),
                                               regardless=True), combine=Combine.ADD),))
MASS = Limit(id="limit.mass", label="robot mass", sources=(X110,), subject=ROBOT, measure=Measure.MASS,
             basis=Basis.MEASURED, per=(Per.EACH_ITEM,), least=Unbounded.UNBOUNDED, most=Mass(50), edges=Edges.ALLOWED, or_meets=(),
             reference=Blank.NOT_APPLICABLE, excludes=(BATTERY,), when=(Stage.INSPECTION,), conditions=(),
             judged_by=Judge.INSPECTORS, allowance=(), consequences=())
# "nominal voltage 12 V" bounds what the battery's maker states, not what a charged battery measures.
BATTERY_VOLTS = Limit(id="limit.battery-voltage", label="nominal voltage 12 V", sources=(X110,), subject=BATTERY,
                      measure=Measure.VOLTAGE, basis=Basis.STATED_BY_MAKER, per=(Per.EACH_ITEM,), least=Voltage(12),
                      most=Voltage(12), edges=Edges.ALLOWED, or_meets=(), reference=Blank.NOT_APPLICABLE, excludes=(),
                      when=(Stage.INSPECTION,), conditions=(), judged_by=Judge.INSPECTORS, allowance=(), consequences=())
START_POSITION = Requirement(id="req.start-position", label="start inside the start zone", sources=(X112,), actor=ROBOT,
                             must=Must.MUST, involves=(own(START),), excludes=(), demands=(
                                 InZone(robot=Tested.ACTOR, part=ROBOT, test=ZoneTest.ENTIRELY_IN,
                                        zones=(own(START),)),),
                             when=(Stage.MATCH_START,), conditions=(), judged_by=Judge.OFFICIALS,
                             allowance=(), consequences=())

def contact_rule(ident: str, label: str, penalty: Penalty, *extra_tiers, conditions=()) -> Requirement:
    return Requirement(id=ident, label=label, sources=(X113,), actor=ROBOT, must=Must.MUST_NOT, involves=(opponent(ROBOT),),
                       excludes=(), demands=(), when=(Stage.WHOLE_MATCH,), conditions=tuple(conditions),
                       judged_by=Judge.OFFICIALS, allowance=(), consequences=(tier(give(penalty)), *extra_tiers))

# A state between two robots: the one it acts on is Tested.OTHER_ROBOT (contact, "apart from each other", "either has
# moved"). Begun by a pin by contact (begun_by), it runs, touching or not. "Pauses while either has moved" (resumes
# as soon as it no longer holds): conditions held False. "Pauses once apart, until the pinning robot moves back;
# ends if that lasts more than 4 s": a Pause (who resumes it, and its end). ended_by: pinned. `timeline` checks it.
APART = Achievement(id="ach.pin-apart", label="2 m apart", sources=(X113,), actor=Actor.ROBOT,
                    test=Observed(nature=Nature.STATE, judged_by=Judge.OFFICIALS, involves=(opponent(ROBOT),)))
MOVED = Achievement(id="ach.pin-moved", label="moved 2 m", sources=(X113,), actor=Actor.ROBOT,
                    test=Observed(nature=Nature.STATE, judged_by=Judge.OFFICIALS, involves=()))
PIN_SIZES = tuple(Dimension(id=i, label=n, sources=(X113,), of=of, measure=m, reference=ref, value=Band(
    nominal=Length(2), least=Length(2), most=Blank.NOT_STATED, exactness=Exactness.EXACT)) for i, n, of, m, ref in (
        ("dim.pin-apart", "2 m apart", APART, Measure.DISTANCE, Tested.OTHER_ROBOT),
        ("dim.pin-moved", "2 m from where the pin began", MOVED, Measure.TRAVEL, Blank.NOT_APPLICABLE)))
PINNING = Achievement(id="ach.pin", label="pin", sources=(X113,), actor=Actor.ROBOT, test=Observed(
    nature=Nature.STATE, judged_by=Judge.OFFICIALS, involves=(opponent(ROBOT),),
    begun_by=(touches(Tested.ACTOR, ROBOT, (Tested.OTHER_ROBOT,), via=(any_copy(CRATE),)),), conditions=tuple(
        InState(robot=w, state=MOVED, holds=False) for w in (Tested.ACTOR, Tested.OTHER_ROBOT)),
    pauses=(Pause(on_any=(InState(robot=Tested.ACTOR, state=APART, holds=True),), resumed_by=(), mover=Tested.ACTOR,
                  ends_after=Duration(4)),),
    ended_by=(InState(robot=Tested.ACTOR, state=ThisState(side=Side.OPPONENT), holds=True),)))

def pin_limit(ident: str, label: str, measure: Measure, least, most) -> Limit:
    return Limit(id=ident, label=label, sources=(X113,), subject=PINNING, measure=measure, basis=Basis.MEASURED,
                 per=(Per.EACH_ITEM,), least=least, most=most, edges=Edges.ALLOWED, or_meets=(), reference=Blank.NOT_APPLICABLE,
                 excludes=(), when=(OPENING, MAIN), conditions=(), judged_by=Judge.OFFICIALS,
                 allowance=(), consequences=(tier(give(MINOR)),))

PIN_TIME = pin_limit("limit.pin-time", "pin at most 5 s", Measure.DURATION, Unbounded.UNBOUNDED, Duration(5))
PIN_WAIT = pin_limit("limit.pin-wait", "wait 3 s before pinning again", Measure.TIME_BETWEEN, Duration(3), Unbounded.UNBOUNDED)
# "A pinned opponent": robots of its other side (OPPONENT, seen from the tested one) pin it: Copy(pin, OPPONENT).
RAM = contact_rule("req.no-ram", "may not ram a pinned opponent", MAJOR,
                   conditions=(InState(robot=Tested.OTHER_ROBOT, state=opponent(PINNING), holds=True),))
RAM_OR_PIN = Exclusive(id="exclusive.ram-pin", label="only the costlier", sources=(X113,), rules=(RAM, PIN_TIME))
FORCING = contact_rule("req.no-forcing", "may not force an opponent to break a rule", MINOR,
                       tier(Waive(rules=()), combine=Combine.ADD))
# An allow-list of a kind of part: `among` names the kind, so it says nothing of the controller or the battery.
MOTOR_LIST = Requirement(id="req.motor-list", label="only motor kinds M1 and M2", sources=(X114,), actor=ROBOT,
                         must=Must.ONLY_THESE, among=(MOTOR,), involves=(own(M1), own(M2)), excludes=(), demands=(),
                         when=(Stage.INSPECTION,), conditions=(), judged_by=Judge.INSPECTORS, allowance=(), consequences=())
MOTOR_COUNT = Limit(id="limit.motor-count", label="at most 4 motors", sources=(X114,), subject=MOTORS,
                    measure=Measure.COUNT, basis=Basis.MEASURED, per=(Per.EACH_ROBOT,), least=Unbounded.UNBOUNDED,
                    most=Count(4), edges=Edges.ALLOWED, or_meets=(), reference=Blank.NOT_APPLICABLE, excludes=(), when=(Stage.INSPECTION,),
                    conditions=(), judged_by=Judge.INSPECTORS, allowance=(), consequences=())
# "a wire on a circuit whose breaker is rated over 20 A": a Measured condition on another part's value, tied to
# the same circuit: the Limit is per (EACH_ITEM, circuit) and the condition per (circuit,), so `robot` judges each
# circuit the claims name (Claim.copy) on its own.
# "Wires a motor's maker fitted need not, while their breaker is the lowest the motor runs on": a state of
# each such wire on its own (Actor.PART, the part bare in involves), left out of the Limit copy by copy (`excludes`).
MAKER_WIRE = Achievement(id="ach.maker-wire-smallest-breaker", label="maker's wire, on the lowest breaker it runs on",
                         sources=(X114,), actor=Actor.PART,
                         test=Observed(nature=Nature.STATE, judged_by=Judge.INSPECTORS, involves=(WIRE, BREAKER)))
WIRE_SIZE = Limit(id="limit.wire-gauge", label="12 AWG or larger", sources=(X114,), subject=WIRE,
                  measure=Measure.WIRE_GAUGE, basis=Basis.MEASURED, per=(Per.EACH_ITEM, CIRCUIT),
                  least=Unbounded.UNBOUNDED, most=WireGauge(12), edges=Edges.ALLOWED, or_meets=(),
                  reference=Blank.NOT_APPLICABLE, excludes=(MAKER_WIRE,), when=(Stage.INSPECTION,),
                  conditions=(Measured(subject=BREAKER, measure=Measure.CURRENT, basis=Basis.STATED_BY_MAKER,
                                       per=(CIRCUIT,), least=Current(20), most=Unbounded.UNBOUNDED,
                                       edges=Edges.BREAKS),), judged_by=Judge.INSPECTORS, allowance=(), consequences=())
# "firmware 4.2 or later": a version is an ordered amount, so "or later" is a least bound, not a label.
CONTROLLER = Thing(id="thing.controller", label="controller", sources=(X114,), kind=ThingKind.ROBOT_PART,
                   belongs=Belonging.EACH_ROBOT, copies=Count(1), part_of=(ROBOT,))
FIRMWARE = Limit(id="limit.controller-firmware", label="firmware 4.2 or later", sources=(X114,), subject=CONTROLLER,
                 measure=Measure.VERSION, basis=Basis.MEASURED, per=(Per.EACH_ITEM,), least=Version(4, 2),
                 most=Unbounded.UNBOUNDED, edges=Edges.ALLOWED, or_meets=(), reference=Blank.NOT_APPLICABLE,
                 excludes=(), when=(Stage.INSPECTION,), conditions=(), judged_by=Judge.INSPECTORS, allowance=(),
                 consequences=())
# "may not touch an opponent's crate still in its starting place": Touches names the piece state; side says whose.
HANDS_OFF = Requirement(id="req.leave-starting-crates", label="leave opponent crates at their start",
                        sources=(X111,), actor=ROBOT, must=Must.MUST_NOT, involves=(opponent(STILL_STARTING),), excludes=(),
                        demands=(touches(Tested.ACTOR, ROBOT, (opponent(STILL_STARTING),)),),
                        when=(OPENING,), conditions=(), judged_by=Judge.OFFICIALS, allowance=(),
                        consequences=(tier(Sanction(penalty=MINOR, times=Times.PER_ITEM, whom=Whom.VIOLATING_ROBOT)),))
# "sold as 2 in., or measuring 1 3/4 to 2 1/4 in.": one rule met in either of two ways, so one Limit with or_meets.
PAD = Thing(id="thing.bumper-pad", label="bumper pad", sources=(X115,), kind=ThingKind.ROBOT_PART,
            belongs=Belonging.EACH_ROBOT, copies=Blank.NOT_APPLICABLE, part_of=(BUMPERS,))
PAD_THICKNESS = Limit(id="limit.pad-thickness", label="2 in. pad", sources=(X115,), subject=PAD,
                      measure=Measure.THICKNESS, basis=Basis.STATED_BY_MAKER, per=(Per.EACH_ITEM,), least=Length(2, "in"),
                      most=Length(2, "in"), edges=Edges.ALLOWED,
                      or_meets=(Bound(basis=Basis.MEASURED, least=Length(Fraction(7, 4), "in"),
                                      most=Length(Fraction(9, 4), "in"), edges=Edges.ALLOWED),),
                      reference=Blank.NOT_APPLICABLE, excludes=(), when=(Stage.INSPECTION,), conditions=(),
                      judged_by=Judge.INSPECTORS, allowance=(), consequences=())
# "may not contact anything outside their station": things empty (anything), excludes the station.
DRIVER = Thing(id="thing.driver", label="driver", sources=(X116,), kind=ThingKind.PERSON,
               belongs=Belonging.EACH_ALLIANCE, copies=Count(3), part_of=())
STATION = Zone(id="zone.station", label="station", term="station", sources=(X116,), form=ZoneForm.VOLUME,
               belongs=Belonging.EACH_ALLIANCE, copies=Count(1), top=Blank.NOT_STATED, tape=Blank.NOT_STATED, part_of=())
STAY = Requirement(id="req.driver-stays", label="stay in the station", sources=(X116,), actor=DRIVER,
                   must=Must.MUST_NOT, involves=(own(STATION),), excludes=(),
                   demands=(touches(Tested.ACTOR, DRIVER, (), excludes=(own(STATION),)),),
                   when=(Stage.WHOLE_MATCH,), conditions=(), judged_by=Judge.OFFICIALS,
                   allowance=(Excuse(all_of=(Allowance.MOMENTARY, Allowance.INCONSEQUENTIAL)), Allowance.SAFETY),
                   consequences=(tier(give(MINOR)),))
# "may not cause an opponent's crate to leave the field": an effect, not contact, so a Causes demand on a piece
# state; "touch any crate inside the opposing dock": where the contact happens is Touches.within.
LEFT_FIELD = Achievement(id="ach.crate-left-field", label="crate left the field", sources=(X117,), actor=Actor.PIECE,
                         test=Observed(nature=Nature.EVENT, judged_by=Judge.OFFICIALS, involves=(CRATE, FIELD)))
NO_EJECT = Requirement(id="req.no-eject", label="keep opponent crates in the field", sources=(X117,), actor=ROBOT,
                       must=Must.MUST_NOT, involves=(opponent(LEFT_FIELD),), excludes=(),
                       demands=(Causes(change=opponent(LEFT_FIELD), within=(), prevents=False),),
                       when=(Stage.WHOLE_MATCH,), conditions=(), judged_by=Judge.OFFICIALS, allowance=(),
                       consequences=(tier(Sanction(penalty=MINOR, times=Times.PER_ITEM, whom=Whom.VIOLATING_ROBOT)),))
DOCK_HANDS_OFF = Requirement(id="req.opening-dock-crates", label="no touching crates in the opposing dock",
                             sources=(X117,), actor=ROBOT, must=Must.MUST_NOT,
                             involves=(any_copy(CRATE), opponent(DOCK)), excludes=(),
                             demands=(touches(Tested.ACTOR, ROBOT, (any_copy(CRATE),), within=(opponent(DOCK),)),),
                             when=(OPENING,), conditions=(), judged_by=Judge.OFFICIALS, allowance=(),
                             consequences=(tier(give(MINOR)),))
# "May not damage the field": a state of a field element (Actor.ELEMENT, the element bare in involves) brought
# about. The field is SHARED, so its state is named bare; an alliance's own element's state takes a Copy.
FIELD_DAMAGED = Achievement(id="ach.field-damaged", label="field damaged", sources=(X117,), actor=Actor.ELEMENT,
                            test=Observed(nature=Nature.EVENT, judged_by=Judge.OFFICIALS, involves=(FIELD,)))
NO_DAMAGE = Requirement(id="req.no-field-damage", label="do not damage the field", sources=(X117,), actor=ROBOT,
                        must=Must.MUST_NOT, involves=(FIELD_DAMAGED,), excludes=(),
                        demands=(Causes(change=FIELD_DAMAGED, within=(), prevents=False),),
                        when=(Stage.WHOLE_MATCH,), conditions=(), judged_by=Judge.OFFICIALS, allowance=(),
                        consequences=(tier(give(MAJOR)),))
# "May not grab a perch's posts": an act only officials tell apart, done through contact. A MUST_NOT's demands are
# enough to break it, so the contact is never the demand (it would forbid every touch of a post): no demand, the
# contact it needs in `conditions` (the rule applies only then), the act in the label (`patterns grab`).
NO_GRAB = Requirement(id="req.no-grab-posts", label="do not grab a perch's posts", sources=(X117,), actor=ROBOT,
                      must=Must.MUST_NOT, involves=(), excludes=(), demands=(), when=(Stage.WHOLE_MATCH,),
                      conditions=(touches(Tested.ACTOR, ROBOT, (any_copy(POSTS),)),), judged_by=Judge.OFFICIALS,
                      allowance=(), consequences=(tier(give(MINOR)),))
# A cost one rule puts on breaking other rules is stated once, as CostOnRules: `cost` adds its tiers to each
# rule's own. "Any rule": rules=(). "Every build rule": those rules, listed (written after them).
CARD, HELD, DISABLED = (Penalty(id=i, label=n, term=n, sources=(X118,), points_to_opponent=Points(0), effect=e)
                        for i, n, e in (
    ("pen.card", "warning card", PenaltyEffect.WARNING), ("pen.held", "match held", PenaltyEffect.MATCH_HELD),
    ("pen.disabled", "disabled", PenaltyEffect.DISABLED)))
# "May give ... again": the trigger is typed (REPEATED); the official's choice is the tier's officials_choose.
ANY_RULE_CARD = CostOnRules(id="cost.later-violation-card", label="a card for breaking any rule again",
                            sources=(X118,), rules=(), consequences=(
                                tier(give(CARD), if_any=(Trigger.REPEATED,), combine=Combine.ADD, choice=True),))
BUILD_RULES = (MASS, BATTERY_VOLTS, MOTOR_LIST, MOTOR_COUNT, WIRE_SIZE, FIRMWARE, PAD_THICKNESS)
PLACED = CostOnRules(id="cost.robot-rules-when-placed", label="build rules at match setup", sources=(X118,),
                     rules=BUILD_RULES, consequences=(
                         tier(give(HELD), at=(Stage.MATCH_START,)),
                         tier(give(DISABLED), if_any=(Trigger.NOT_QUICK_FIX,), at=(Stage.MATCH_START,))))
# A state's own conditions use the same kinds a rule does. The setting of the element a robot touches: an element
# state named in Touches.things (any perch of its alliance set high), one state and one Award per value.
PERCH_HIGH = Achievement(id="ach.perch-set-high", label="perch set high", sources=(X142,), actor=Actor.ELEMENT,
                         test=Observed(nature=Nature.STATE, judged_by=Judge.OFFICIALS, involves=(PERCH,)))
ON_HIGH = Achievement(id="ach.on-high-perch", label="on a perch set high", term=Blank.NOT_STATED, sources=(X142,), actor=Actor.ROBOT,
                      test=Observed(nature=Nature.STATE, judged_by=Judge.OFFICIALS, involves=(),
                                    conditions=(touches(Tested.ACTOR, ROBOT, (own(PERCH_HIGH),)),)))
HIGH_AWARD = Award(id="award.on-high-perch", label="4 more points", term=Blank.NOT_STATED, sources=(X142,), achievement=ON_HIGH,
                   value=Points(4), during=(MAIN,), assessed=CheckedAt(at=Instant(122), reached_by=Blank.NOT_APPLICABLE),
                   levels=BOTH, credit_event=CreditEvent.CHECKED)
# Another state of the same piece: InState in the piece state's conditions ("not still in its starting place").
# "Rests on" is support, not contact: a crate only leaning against another is not stacked (Support.SOME).
STACKED = Achievement(id="ach.crate-stacked", label="stacked crate", sources=(X142,), actor=Actor.PIECE,
                      test=Observed(nature=Nature.STATE, judged_by=Judge.OFFICIALS, involves=(CRATE,), conditions=(
                          touches(Tested.ACTOR, CRATE, (any_copy(CRATE),), support=Support.SOME),
                          InState(robot=Tested.ACTOR, state=STILL_STARTING, holds=False))))
STACK_HANDS_OFF = Requirement(id="req.leave-opponent-stacks", label="no touching opponent stacked crates",
                              sources=(X142,), actor=ROBOT, must=Must.MUST_NOT, involves=(), excludes=(),
                              demands=(touches(Tested.ACTOR, ROBOT, (opponent(STACKED),)),), when=(OPENING, MAIN),
                              conditions=(), judged_by=Judge.OFFICIALS, allowance=(), consequences=())
# In a piece state the robot named bare is THAT robot (the one the row using the state is about), here
# "touches that robot and nothing else but the floor"; Copy(ROBOT, OWN) would be any robot of its alliance.
CONTROLLED = Achievement(id="ach.crate-controlled", label="crate the robot controls", sources=(X142,),
                         actor=Actor.PIECE, test=Observed(nature=Nature.STATE, judged_by=Judge.OFFICIALS,
                                                          involves=(CRATE,), conditions=(
                             touches(Tested.ACTOR, CRATE, (ROBOT,)),
                             touches(Tested.ACTOR, CRATE, (), excludes=(ROBOT, FLOOR), touching=False))))
# A state defined by how many it has: a Measured COUNT in its conditions; "at most 3 times": a Limit OCCURRENCES.
LOADED = Achievement(id="ach.loaded", label="controlling 2 or more crates", sources=(X142,), actor=Actor.ROBOT,
                     test=Observed(nature=Nature.STATE, judged_by=Judge.OFFICIALS, involves=(), conditions=(
                         Measured(subject=CONTROLLED, measure=Measure.COUNT, basis=Basis.MEASURED, per=(Per.EACH_ROBOT,),
                                  least=Count(2), most=Unbounded.UNBOUNDED, edges=Edges.ALLOWED),)))
LOADED_TIMES = Limit(id="limit.loaded-times", label="at most 3 times", sources=(X142,), subject=LOADED,
                     measure=Measure.OCCURRENCES, basis=Basis.MEASURED, per=(Per.EACH_ROBOT,), least=Unbounded.UNBOUNDED,
                     most=Count(3), edges=Edges.ALLOWED, or_meets=(), reference=Blank.NOT_APPLICABLE, excludes=(),
                     when=(Stage.WHOLE_MATCH,), conditions=(), judged_by=Judge.OFFICIALS, allowance=(),
                     consequences=(tier(give(MINOR)),))
# An act that is itself only at a stated time: Observed.when (a WINDOW). "Both alliances": EACH_ALLIANCE.
CALL_WINDOW = Period(id="period.call-window", label="first 30 s of Main", sources=(X143,), kind=PeriodKind.WINDOW,
                     start=Instant(20), end=Instant(50), control=Blank.NOT_APPLICABLE)
CALL_BUTTON = Thing(id="thing.call-button", label="call button", term="call button", sources=(X143,), kind=ThingKind.FIXED_STRUCTURE,
                    belongs=Belonging.EACH_ALLIANCE, copies=Count(1), part_of=(FIELD,))
CALLED = Achievement(id="ach.call-pressed", label="call button pressed", term=Blank.NOT_STATED, sources=(X143,), actor=Actor.ALLIANCE,
                     test=Observed(nature=Nature.EVENT, judged_by=Judge.FIELD_SYSTEM, involves=(own(CALL_BUTTON),),
                                   when=(CALL_WINDOW,)))
BOTH_CALLED = Achievement(id="ach.both-called", label="both alliances called", term=Blank.NOT_STATED, sources=(X143,), actor=Actor.ALLIANCE,
                          test=CountAtLeast(counts=(CALLED,), at_least=Count(1), whose=Whose.EACH_ALLIANCE))
CALL_AWARD = Award(id="award.both-called", label="1 more assist credit", term=Blank.NOT_STATED, sources=(X143,), achievement=BOTH_CALLED,
                   value=OtherCredit(1), during=(), assessed=END, levels=QUAL)
# Penalties of one kind that add up within one match, from any rules: an AddsUp per match level (never a trigger
# or a CostOnRules). A match log lists each card as given; `score` converts and disqualifies.
DQ_CARD = Penalty(id="pen.dq-card", label="disqualifying card", term="disqualifying card", sources=(X144,),
                  points_to_opponent=Points(0),
                  effect=PenaltyEffect.DISQUALIFIED)
TEAM_CARDS = AddsUp(id="addsup.team-cards", label="second card in a match", sources=(X144,), penalty=CARD,
                    count=Count(2), becomes=DQ_CARD, per=Per.EACH_TEAM, levels=QUAL)
ALLIANCE_CARDS = AddsUp(id="addsup.alliance-cards", label="second card to an alliance in a playoff match",
                        sources=(X144,), penalty=CARD, count=Count(2), becomes=DQ_CARD, per=Per.EACH_ALLIANCE,
                        levels=(MatchLevel.PLAYOFF,))
# One number on each of several counts: ONE CountAtLeast over them with each=True (it occurs once per shelf that
# reaches 4), counted by the bonus; 4 is written once.
SHELVES = [Thing(id=f"thing.shelf-{k}", label=f"shelf {k}", term=f"shelf {k}", sources=(X144,), kind=ThingKind.FIXED_STRUCTURE,
                 belongs=Belonging.EACH_ALLIANCE, copies=Count(1), part_of=(BIN,)) for k in (1, 2, 3)]
ON_SHELF = [Achievement(id=f"ach.crate-on-shelf-{k}", label=f"crate on shelf {k}", sources=(X144,), term=Blank.NOT_STATED,
                        actor=Actor.ALLIANCE, test=Observed(nature=Nature.STATE, judged_by=Judge.OFFICIALS,
                                                           involves=(any_copy(CRATE), own(shelf))))
            for k, shelf in enumerate(SHELVES, 1)]
SHELF_FULL = Achievement(id="ach.shelf-full", label="shelf holding 4 crates", term=Blank.NOT_STATED, sources=(X144,), actor=Actor.ALLIANCE,
                         test=CountAtLeast(counts=tuple(ON_SHELF), at_least=Count(4), whose=Whose.OWN, each=True))
STOCKED = Achievement(id="ach.stocked-bin", label="stocked bin", term="stocked bin", sources=(X144,), actor=Actor.ALLIANCE,
                      test=CountAtLeast(counts=(SHELF_FULL,), at_least=Count(3), whose=Whose.OWN, instead=(
                          OtherThreshold(at_least=Count(2), if_reached=(EARLY,), events=()),)))
STOCKED_AWARD = Award(id="award.stocked-bin", label="stocked bin", term="stocked bin", sources=(X144,), achievement=STOCKED,
                      value=RankingPoints(1), during=(), assessed=END, levels=QUAL)
# Groups of neighbouring copies, counted to give the most ("3 neighbouring slots holding a crate make a chain; a crate
# counts in one chain only"): the state holds once per run (Measured.groups RUNS, least 3, per the rack); a match log
# lists the slots holding a crate (Happened.copies) and `score` works out the chains. SETS: groups with no order.
RACK = Thing(id="thing.rack", label="rack", term="rack", sources=(X145,), kind=ThingKind.FIXED_STRUCTURE,
             belongs=Belonging.EACH_ALLIANCE, copies=Count(1), part_of=(FIELD,))
SLOT = Thing(id="thing.rack-slot", label="rack slot", term="slot", sources=(X145,), kind=ThingKind.FIXED_STRUCTURE,
             belongs=Belonging.EACH_ALLIANCE, copies=Count(7), part_of=(RACK,))
SLOT_FULL = Achievement(id="ach.slot-holding-crate", label="slot holding a crate", sources=(X145,), actor=Actor.ELEMENT,
                        test=Observed(nature=Nature.STATE, judged_by=Judge.OFFICIALS, involves=(SLOT, any_copy(CRATE))))
CHAIN = Achievement(id="ach.chain", label="chain", term="chain", sources=(X145,), actor=Actor.ALLIANCE, test=Observed(
    nature=Nature.STATE, judged_by=Judge.OFFICIALS, involves=(), conditions=(
        Measured(subject=SLOT_FULL, measure=Measure.COUNT, basis=Basis.MEASURED, per=(Per.EACH_ALLIANCE, RACK),
                 least=Count(3), most=Unbounded.UNBOUNDED, edges=Edges.ALLOWED, groups=Groups.RUNS),)))
CHAIN_AWARD = Award(id="award.chain", label="chain", term="chain", sources=(X145,), achievement=CHAIN, value=Points(4), during=(MAIN,),
                    assessed=END, levels=BOTH, credit_event=CreditEvent.CHECKED)
# A Gap only for what no row can hold: points that grow with a measured size (per counted item: Award.each_beyond).
# Facts the answers need (`explain Need`) that the book does not state: NotStated, with the reason (a role covers its sizes).
NOT_SAID = tuple(NotStated(id=f"notstated.{i}", label=f"not stated: {i}", role=r, measure=m, stage=st, reason=why)
                 for i, r, m, st, why in (
    ("perimeter", PartRole.PERIMETER, *(Blank.NOT_APPLICABLE,) * 2, "the rule book defines no frame outline"),
    ("starting-height", PartRole.ROBOT, Measure.HEIGHT, Stage.MATCH_START, "X108 bounds the height only in play"),
    ("bumper-top", PartRole.BUMPERS, Measure.TOP_ABOVE, Stage.WHOLE_MATCH, "no height is given for the bumpers"),
    ("bumper-bottom", PartRole.BUMPERS, Measure.BOTTOM_ABOVE, Stage.WHOLE_MATCH, "no height is given for the bumpers"))) + (
    NotStated(id="notstated.crate-mass", label="crate weight", role=Blank.NOT_APPLICABLE, measure=Measure.MASS,
              stage=Blank.NOT_APPLICABLE, piece=CRATE, sources=(X103,), reason="X103 gives a crate's size, not its weight"),)
HEIGHT_POINTS = Gap(id="gap.perch-height-points", label="1 point per full 10 cm above the perch", sources=(X105,),
                    touches=(PERCH_AWARD,), missing="Points that grow with a measured amount (1 point per full 10 cm "
                                                    "of height). An Award gives a fixed value per occurrence.")
