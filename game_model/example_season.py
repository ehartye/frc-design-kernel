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
# A Source quotes its rule's exact words, here read from the rule book above (a real season loops over `quotes`).
RULE_BOOK = {k: " ".join(t.split()) for k, t in re.findall(r"^  (X\d{3}) (.*?)(?=^  X\d{3} |\Z)", __doc__, re.S | re.M)}

def rule(key: str, kind: SourceKind = SourceKind.NUMBERED_RULE) -> Source:
    return Source(id=f"src.{key.lower()}", label=f"rule {key}", key=key, kind=kind,
                  document=BOOK, page=1, quote=RULE_BOOK[key], coverage=Coverage.COVERED)

(X101, X103, X104, X105, X106, X107, X108, X109, X110, X111, X112, X113, X114, X115, X116, X117, X118, X119, X142,
 X143, X144, X145) = (rule(k) for k in sorted(set(RULE_BOOK) - {"X102"}))
X102 = rule("X102", SourceKind.SECTION)

# Whose copy: a row that exists once per owner (each alliance's, team's or robot's) is named through Copy in
# every field that accepts one, seen from the one the row is about. A SHARED row is named bare.
def own(row) -> Copy: return Copy(of=row, side=Side.OWN)
def opponent(row) -> Copy: return Copy(of=row, side=Side.OPPONENT)
def any_copy(row) -> Copy: return Copy(of=row, side=Side.ANY)
def touches(who: Tested, part, things: tuple, excludes=(), via=(), within=(), touching=True,
            support=Support.CONTACT) -> Touches:
    return Touches(robot=who, part=part, things=things, excludes=excludes, via=via, within=within, touching=touching,
                   support=support)

GAME = Game(id="game", label="match", sources=(X101,), alliances=Count(2), robots_per_alliance=Count(3),
            teams_per_alliance=Count(3), match_end=Instant(120), momentary_under=Duration(3), continuous_over=Duration(10),
            evidence_cutoff=date(2000, 1, 1), year=2000, name="CRATE DASH")
OPENING = Period(id="period.opening", label="Opening", sources=(X101,), kind=PeriodKind.PHASE,
                 start=Instant(0), end=Instant(20), control=Control.AUTONOMOUS)
MAIN = Period(id="period.main", label="Main", sources=(X101,), kind=PeriodKind.PHASE,
              start=Instant(20), end=Instant(120), control=Control.DRIVER_OPERATED)
CLOSING = Period(id="period.closing", label="closing window", sources=(X101,), kind=PeriodKind.WINDOW,
                 start=Instant(100), end=Instant(120), control=Blank.NOT_APPLICABLE)

# ---- field, robot and parts. A FEATURE is a point or edge that a size is measured from. The field's long size: DEPTH.
FIELD = Thing(id="thing.field", label="field", term="field", sources=(X102,), kind=ThingKind.FIELD, belongs=Belonging.SHARED,
              copies=Count(1), part_of=())
BIN = Thing(id="thing.bin", label="bin", term="bin", sources=(X102,), kind=ThingKind.FIXED_STRUCTURE,
            belongs=Belonging.EACH_ALLIANCE, copies=Count(1), part_of=(FIELD,))
PERCH = Thing(id="thing.perch", label="perch", term="perch", sources=(X102,), kind=ThingKind.FIXED_STRUCTURE,
              belongs=Belonging.EACH_ALLIANCE, copies=Count(1), part_of=(FIELD,))
BIN_CENTER = Thing(id="thing.bin-center", label="bin's center", term=Blank.NOT_STATED, sources=(X102,), kind=ThingKind.FEATURE,
                   belongs=Belonging.EACH_ALLIANCE, copies=Count(1), part_of=(BIN,))
PERCH_EDGE = Thing(id="thing.perch-near-edge", label="near edge of the perch", term=Blank.NOT_STATED, sources=(X102,), kind=ThingKind.FEATURE,
                   belongs=Belonging.EACH_ALLIANCE, copies=Count(1), part_of=(PERCH,))
BIN_TO_PERCH = Dimension(id="dim.bin-to-perch", label="bin's center to the perch's near edge", sources=(X102,),
                         of=BIN_CENTER, measure=Measure.HORIZONTAL_DISTANCE, reference=own(PERCH_EDGE),
                         value=Band(nominal=Length(Fraction(3, 2)), least=Blank.NOT_STATED, most=Blank.NOT_STATED,
                                    exactness=Exactness.NOMINAL))
FIELD_SIZE = tuple(Dimension(id=f"dim.field-{m.name.lower()}", label=f"field {m.name.lower()}", sources=(X102,), of=FIELD,
                             measure=m, reference=Blank.NOT_APPLICABLE, value=Band(nominal=Length(v), least=Blank.NOT_STATED,
                             most=Blank.NOT_STATED, exactness=Exactness.NOMINAL)) for m, v in ((Measure.DEPTH, 16), (Measure.WIDTH, 8)))
ROBOT = Thing(id="thing.robot", label="robot", term="robot", sources=(X101,), kind=ThingKind.ROBOT,
              belongs=Belonging.EACH_ALLIANCE, copies=Count(3), part_of=())
# The part a Thing plays on the robot (`explain PartRole`): a question names the role, never a row id.
BUMPERS = Thing(id="thing.bumpers", label="bumpers", term="bumpers", sources=(X108,), kind=ThingKind.ROBOT_PART,
                belongs=Belonging.EACH_ROBOT, copies=Blank.NOT_APPLICABLE, part_of=(ROBOT,), roles=(PartRole.BUMPERS,))
# "Only via its bumpers" (every other part may not touch): the whole less that part is a part with leaves_out.
BODY = Thing(id="thing.robot-less-bumpers", label="robot, bumpers excluded", term=Blank.NOT_STATED, sources=(X105,), kind=ThingKind.ROBOT_PART,
             belongs=Belonging.EACH_ROBOT, copies=Count(1), part_of=(ROBOT,), leaves_out=(BUMPERS,))
POSTS = Thing(id="thing.perch-posts", label="perch posts", term="posts", sources=(X105,), kind=ThingKind.FIXED_STRUCTURE,
              belongs=Belonging.EACH_ALLIANCE, copies=Count(2), part_of=(PERCH,))
BATTERY = Thing(id="thing.battery", label="battery", term="battery", sources=(X110,), kind=ThingKind.ROBOT_PART,
                belongs=Belonging.EACH_ROBOT, copies=Count(1), part_of=(ROBOT,), roles=(PartRole.BATTERY,))
# "Only motor kinds M1 and M2": the kind the list ranges over ("motor") is a Thing too; M1 and M2 are not part_of it.
M1, M2, MOTOR = (Thing(id=f"thing.motor{s}", label=n, sources=(X114,), kind=ThingKind.ROBOT_PART,
                       belongs=Belonging.EACH_ROBOT, copies=Blank.NOT_APPLICABLE, part_of=(ROBOT,))
                 for s, n in (("-m1", "M1"), ("-m2", "M2"), ("", "motor")))
# A group lists its members, written after them; a rule that names a new group gets it where the rule is.
MOTORS = Thing(id="thing.allowed-motors", label="motor kinds M1 and M2", sources=(X114,), kind=ThingKind.GROUPING,
               belongs=Belonging.EACH_ROBOT, copies=Blank.NOT_APPLICABLE, part_of=(), members=(M1, M2))
CIRCUIT = Thing(id="thing.circuit", label="circuit", sources=(X114,), kind=ThingKind.ROBOT_PART,
                belongs=Belonging.EACH_ROBOT, copies=Blank.NOT_APPLICABLE, part_of=(ROBOT,))
WIRE = Thing(id="thing.wire", label="wire", sources=(X114,), kind=ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT,
             copies=Blank.NOT_APPLICABLE, part_of=(CIRCUIT,))
BREAKER = Thing(id="thing.breaker", label="the circuit's breaker", sources=(X114,), kind=ThingKind.ROBOT_PART,
                belongs=Belonging.EACH_ROBOT, copies=Blank.NOT_APPLICABLE, part_of=(CIRCUIT,))
DOCK = Zone(id="zone.dock", label="dock", term="dock zone", sources=(X102,), form=ZoneForm.VOLUME,
            belongs=Belonging.EACH_ALLIANCE, copies=Count(1), top=Unbounded.UNBOUNDED, tape=Tape.INCLUDED, part_of=(FIELD,))
START = Zone(id="zone.start", label="start zone", term="start zone", sources=(X105,), form=ZoneForm.VOLUME,
             belongs=Belonging.EACH_ALLIANCE, copies=Count(1), top=Blank.NOT_STATED, tape=Blank.NOT_STATED, part_of=(FIELD,))

# ---- pieces: one total per alliance, and the places that share it ("the opposing alliance's dock": opponent(DOCK)).
CRATE = Piece(id="piece.crate", label="crate", term="crate", sources=(X103,), shape=Shape.CUBE, firmness=Firmness.RIGID,
              belongs=Belonging.EACH_ALLIANCE)
CRATE_SIDE = Dimension(id="dim.crate-side", label="crate", sources=(X103,), of=CRATE, measure=Measure.WIDTH,
                       value=Band(nominal=Length(300, "mm"), least=Length(295, "mm"), most=Length(305, "mm"),
                                  exactness=Exactness.NOMINAL), reference=Blank.NOT_APPLICABLE)
CRATES = Supply(id="supply.crates", label="crates", sources=(X103,), piece=CRATE, at=FIELD,
                whose=Belonging.EACH_ALLIANCE, least=Count(12), most=Count(12), chosen=Choice.FIXED, share_of=())
PRELOAD = Supply(id="supply.preload", label="preload", sources=(X103,), piece=CRATE, at=own(ROBOT),
                 whose=Belonging.EACH_ROBOT, least=Count(0), most=Count(1), chosen=Choice.TEAMS_CHOOSE, share_of=(CRATES,))
IN_DOCK = Supply(id="supply.dock", label="the rest", sources=(X103,), piece=CRATE, at=opponent(DOCK),
                 whose=Belonging.EACH_ALLIANCE, least=Count(9), most=Count(12), chosen=Choice.TEAMS_CHOOSE,
                 share_of=(CRATES,))
# A state of a single piece (Actor.PIECE) picks out some pieces of a kind; it earns nothing itself. Its place
# and contact are its conditions, never its label; a history ("never") is the officials' to see.
FLOOR = Thing(id="thing.floor", label="floor", term="floor", sources=(X111,), kind=ThingKind.FIXED_STRUCTURE,
              belongs=Belonging.SHARED, copies=Count(1), part_of=(FIELD,))
NEVER_FLOOR = Achievement(id="ach.crate-never-on-floor", label="crate that never touched the floor", sources=(X111,),
                          actor=Actor.PIECE, test=Observed(nature=Nature.STATE, judged_by=Judge.OFFICIALS,
                                                           involves=(CRATE,), conditions=(
                              touches(Tested.ACTOR, CRATE, (FLOOR,), touching=False),)))
STILL_STARTING = Achievement(id="ach.crate-still-at-start", label="crate still in its starting place", sources=(X111,),
                             actor=Actor.PIECE, test=Observed(nature=Nature.STATE, judged_by=Judge.OFFICIALS,
                                                              involves=(CRATE,)))

BOTH = (MatchLevel.QUALIFICATION, MatchLevel.PLAYOFF)
QUAL = (MatchLevel.QUALIFICATION,)
END = CheckedAt(at=Instant(120), reached_by=Blank.NOT_APPLICABLE)

IN_BIN = Achievement(id="ach.crate-in-bin", label="crate in bin", term="crate in bin", sources=(X104,), actor=Actor.ALLIANCE,
                     test=Observed(nature=Nature.EVENT, judged_by=Judge.FIELD_SYSTEM, involves=(any_copy(CRATE), own(BIN))))
BIN_OPEN = Award(id="award.bin-opening", label="crate in bin", term="crate in bin", sources=(X104,), achievement=IN_BIN,
                 value=Points(5), during=(OPENING,), assessed=CountedUntil(until=Instant(20)), levels=BOTH,
                 credit_event=CreditEvent.SENSED)
BIN_MAIN = Award(id="award.bin-main", label="crate in bin", term="crate in bin", sources=(X104,), achievement=IN_BIN,
                 value=Points(3), during=(MAIN,), assessed=CountedUntil(until=Instant(120)), levels=BOTH,
                 credit_event=CreditEvent.SENSED)
BIN_CAP = Cap(id="cap.bin", label="at most 60", sources=(X104,), over=(BIN_OPEN, BIN_MAIN), per=CapScope.EACH_ALLIANCE,
              most=Points(60))
# "Only crates that never touched the floor": the scoring event involves that piece state.
CLEAN = Achievement(id="ach.clean-crate-in-bin", label="crate in bin, never on the floor", term=Blank.NOT_STATED, sources=(X111,),
                    actor=Actor.ALLIANCE, test=Observed(nature=Nature.EVENT, judged_by=Judge.OFFICIALS,
                                                        involves=(any_copy(NEVER_FLOOR), own(BIN))))
CLEAN_AWARD = Award(id="award.clean-crate", label="1 more point", term=Blank.NOT_STATED, sources=(X111,), achievement=CLEAN,
                    value=Points(1), during=(OPENING, MAIN), assessed=CountedUntil(until=Instant(120)), levels=BOTH,
                    credit_event=CreditEvent.ENTERED)

# A robot's state is defined by where it is and what it touches: InZone and Touches in its conditions.
# "At any point in Opening": the state counts once it held at any moment (CheckedAt.any_moment).
LEFT = Achievement(id="ach.left-start", label="left start zone", term="left start zone", sources=(X105,), actor=Actor.ROBOT,
                   test=Observed(nature=Nature.STATE, judged_by=Judge.OFFICIALS, involves=(), conditions=(
                       InZone(robot=Tested.ACTOR, part=ROBOT, test=ZoneTest.NOT_IN, zones=(own(START),)),)))
LEFT_AWARD = Award(id="award.left-start", label="left start zone", term="left start zone", sources=(X105,), achievement=LEFT,
                   value=Points(2), during=(OPENING,), credit_event=CreditEvent.REACHED, levels=BOTH,
                   assessed=CheckedAt(at=Instant(20), reached_by=Blank.NOT_APPLICABLE, any_moment=True))
# "A partner pushed in violation of X109" (what X109 forbids, from its side): X109 ends at 120 s, the perch is checked
# at 122 s, so the state holds from its first moment in the window on (ever_in); `when` (only then) would be dead.
PUSHED = Achievement(id="ach.pushed-on-perch", label="pushed in violation of X109", sources=(X105, X109),
                     actor=Actor.ROBOT, test=Observed(nature=Nature.STATE, judged_by=Judge.OFFICIALS, involves=(),
                                                      ever_in=(CLOSING,), conditions=(
    touches(Tested.ACTOR, ROBOT, (own(PERCH),)), touches(Tested.ACTOR, ROBOT, (opponent(ROBOT),), via=(any_copy(CRATE),)))))
# "Touching only its perch, crates and other robots that are themselves on their perch": the others in the state
# being defined are ThisState (a row cannot name itself), in the only-contacting list.
ON_PERCH = Achievement(id="ach.on-perch", label="on perch", term="on perch", sources=(X105,), actor=Actor.ROBOT,
                       test=Observed(nature=Nature.STATE, judged_by=Judge.OFFICIALS, involves=(), conditions=(
                           touches(Tested.ACTOR, ROBOT, (own(PERCH),)), touches(Tested.ACTOR, ROBOT, (), excludes=(
                               own(PERCH), any_copy(CRATE), ThisState(side=Side.ANY), own(PUSHED)), touching=False),
                           touches(Tested.ACTOR, BODY, (own(POSTS),), touching=False))))
PERCH_AWARD = Award(id="award.on-perch", label="on perch", term="on perch", sources=(X105,), achievement=ON_PERCH, value=Points(6),
                    during=(MAIN,), assessed=CheckedAt(at=Instant(122), reached_by=Blank.NOT_APPLICABLE), levels=BOTH,
                    credit_event=CreditEvent.CHECKED)
PERCH_CAP = Cap(id="cap.perch", label="at most 2 robots", sources=(X105,), over=(PERCH_AWARD,),
                per=CapScope.EACH_ALLIANCE, most=Count(2))

# A count over some periods counts that period's Award ("3 in Opening": BIN_OPEN).
# A value the sources give per kind of event: an EventKind row, and `events` where the value differs. Of the
# other thresholds that apply, the last listed is used, so the general ones come first.
# Each kind names its level (`explain EventLevel`), the answers' name for it.
CHAMPS = EventKind(id="event.championship", label="championship events", sources=(X106,),
                   level=EventLevel.FIRST_CHAMPIONSHIP)
OTHER_EVENTS = EventKind(id="event.other", label="events other than championships", sources=(X106,),
                         level=EventLevel.REGIONAL_OR_DISTRICT_EVENT)
EARLY = Achievement(id="ach.early-start", label="early start", term="early start", sources=(X106,), actor=Actor.ALLIANCE,
                    test=CountAtLeast(counts=(BIN_OPEN,), at_least=Count(3), instead=(), whose=Whose.OWN))
FULL = Achievement(id="ach.full-bin", label="full bin", term="full bin", sources=(X106,), actor=Actor.ALLIANCE,
                   test=CountAtLeast(counts=(IN_BIN,), at_least=Count(10), whose=Whose.OWN, instead=(
                       OtherThreshold(at_least=Count(8), if_reached=(EARLY,), events=()),
                       OtherThreshold(at_least=Count(12), if_reached=(), events=(CHAMPS,)),
                       OtherThreshold(at_least=Count(10), if_reached=(EARLY,), events=(CHAMPS,)))))
FULL_AWARD = Award(id="award.full-bin", label="full bin", term="full bin", sources=(X106,), achievement=FULL, value=RankingPoints(1),
                   during=(), assessed=END, levels=QUAL)
PERCHED = Achievement(id="ach.perch-bonus", label="perch bonus", term="perch bonus", sources=(X107,), actor=Actor.ALLIANCE,
                      test=PointsAtLeast(sums=(PERCH_AWARD,), at_least=Points(12)))
PERCHED_AWARD = Award(id="award.perch-bonus", label="perch bonus", term="perch bonus", sources=(X107,), achievement=PERCHED,
                      value=RankingPoints(1), during=(), assessed=END, levels=QUAL)
WIN = Achievement(id="ach.win", label="win", term="win", sources=(X107,), actor=Actor.ALLIANCE, test=Result.WIN)
TIE = Achievement(id="ach.tie", label="tie", term="tie", sources=(X107,), actor=Actor.ALLIANCE, test=Result.TIE)
WIN_AWARD, TIE_AWARD = (Award(id=f"award.{a.label}", label=a.label, term=a.label, sources=(X107,), achievement=a, value=RankingPoints(v),
                              during=(), assessed=END, levels=QUAL) for a, v in ((WIN, 2), (TIE, 1)))
# A credit that is neither match points nor ranking points: OtherCredit. Both alliances reach it (EACH_ALLIANCE).
ASSIST = Achievement(id="ach.assist", label="assist", term="assist", sources=(X107,), actor=Actor.ALLIANCE,
                     test=CountAtLeast(counts=(IN_BIN,), at_least=Count(5), instead=(), whose=Whose.EACH_ALLIANCE))
ASSIST_AWARD = Award(id="award.assist", label="assist credit", term="assist", sources=(X107,), achievement=ASSIST,
                     value=OtherCredit(1), during=(), assessed=END, levels=QUAL)

# A state of the alliance that ends after a time or a count, whichever comes first: Dimensions of the state
# (DURATION) and of what is counted in it (OCCURRENCES, reference the state). Points that need the state are an
# achievement with that state in `conditions`; the grace after the state ends is a GRACE Dimension of the state.
SURGE = Achievement(id="ach.surge", label="surge", term="surge", sources=(X119,), actor=Actor.ALLIANCE,
                    test=Observed(nature=Nature.STATE, judged_by=Judge.FIELD_SYSTEM, involves=()))
SURGED = Achievement(id="ach.surged-crate", label="crate in bin during a surge", term=Blank.NOT_STATED, sources=(X119,), actor=Actor.ALLIANCE,
                     test=Observed(nature=Nature.EVENT, judged_by=Judge.FIELD_SYSTEM,
                                   involves=(any_copy(CRATE), own(BIN)),
                                   conditions=(InState(robot=Tested.ACTOR, state=SURGE, holds=True),)))

def surge_size(ident: str, label: str, of: Achievement, measure: Measure, most, reference) -> Dimension:
    return Dimension(id=ident, label=label, sources=(X119,), of=of, measure=measure, reference=reference,
                     value=Band(nominal=most, least=Blank.NOT_STATED, most=most, exactness=Exactness.EXACT))

SURGE_SIZES = (surge_size("dim.surge-time", "surge lasts 8 s", SURGE, Measure.DURATION, Duration(8), Blank.NOT_APPLICABLE),
               surge_size("dim.surge-crates", "or until 3 crates", SURGED, Measure.OCCURRENCES, Count(3), own(SURGE)),
               surge_size("dim.surge-grace", "2 s after it ends", SURGE, Measure.GRACE, Duration(2), Blank.NOT_APPLICABLE))
SURGE_ONCE = Limit(id="limit.surge-once", label="once in Main", sources=(X119,), subject=SURGE,
                   measure=Measure.OCCURRENCES, basis=Basis.MEASURED, per=(Per.EACH_ALLIANCE,),
                   least=Unbounded.UNBOUNDED, most=Count(1), edges=Edges.ALLOWED, or_meets=(),
                   reference=Blank.NOT_APPLICABLE, excludes=(), when=(MAIN,), conditions=(),
                   judged_by=Judge.FIELD_SYSTEM, allowance=(), consequences=())
SURGED_AWARD = Award(id="award.surged-crate", label="2 more points", term=Blank.NOT_STATED, sources=(X119,), achievement=SURGED,
                     value=Points(2), during=(MAIN,), assessed=CountedUntil(until=Instant(120)), levels=BOTH,
                     credit_event=CreditEvent.SENSED)
# Items collected and later spent: a Store, written after what fills and uses it. What fills it while a state holds
# does not count, so the filling event is its own achievement with that state in `conditions` (holds False).
VAULT = Thing(id="thing.vault", label="vault", term="vault", sources=(X119,), kind=ThingKind.FIXED_STRUCTURE,
              belongs=Belonging.EACH_ALLIANCE, copies=Count(1), part_of=(FIELD,))
VAULTED = Achievement(id="ach.crate-in-vault", label="crate put in the vault, not surging", term=Blank.NOT_STATED, sources=(X119,),
                      actor=Actor.ALLIANCE, test=Observed(nature=Nature.EVENT, judged_by=Judge.FIELD_SYSTEM,
                                                          involves=(any_copy(CRATE), own(VAULT)),
                                                          conditions=(InState(robot=Tested.ACTOR, state=SURGE, holds=False),)))
VAULT_STORE = Store(id="store.vault", label="crates stored toward a surge", sources=(X119,), holder=Actor.ALLIANCE,
                    fills=(VAULTED,), most=Count(2), used_by=(Use(achievement=SURGE, count=Count(2)),))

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
