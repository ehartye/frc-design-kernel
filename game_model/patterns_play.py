"""Manual phrasings about states, costs, scoring, setup, labels and scope, and where they go (see patterns.py).
The words are general or from the invented example game; no real game's nouns or rules."""

PLAY_PATTERNS: tuple[tuple[str, str], ...] = (
    # states, conditions, exceptions
    ("a state the rules define ('pinned', 'in control', 'held up by a partner on its perch')",
     "an Achievement (Observed STATE) of whoever is in it (Actor ROBOT, PERSON, PIECE, ELEMENT, PART or ALLIANCE), with "
     "no Award if it earns nothing; a state the rule describes without a name is its own Achievement citing that "
     "rule."),
    ("a robot's or person's state defined by where it is and what it touches ('bumpers partly in the zone', 'fully "
     "beyond the line', 'has left its start area', 'touching its perch', 'may only be contacting A, B and C', 'no "
     "longer touching the floor')",
     "Observed.conditions, each on Tested.ACTOR: InZone (PARTLY_IN, ENTIRELY_IN, NOT_IN, of the part the rule "
     "names) and Touches; 'only contacting A-C': Touches(things=(), excludes=(A, B, C), touching=False); 'no "
     "longer touching the floor': Touches(things=(floor,), touching=False). `involves` keeps only what no "
     "condition holds. 'No more than 1 robot fully beyond the line': that robot state, and a Limit COUNT of it "
     "per alliance."),
    ("'a crate is scored if it is not touching a robot of that alliance and is inside the bin', 'crates inside "
     "the opposing dock' (a piece state defined by where the piece is and what it touches)",
     "the piece state's Observed.conditions, on Tested.ACTOR with the kind as `part`: Touches(part=crate, "
     "things=(Copy(robot, OWN),), touching=False), InZone(part=crate, ENTIRELY_IN, Copy(dock, OPPONENT)); "
     "whose copy is seen from the robot, person or alliance the row using the state is about. Never a Zone in "
     "its involves."),
    ("'may not contact a ball scored in an opponent's bin', 'de-score a piece scored on the opposing goal' "
     "(a state of SHARED pieces, defined from the scorer's side, named from the other side)",
     "write the scoring state once, its places and robots by side (Copy(bin, OWN), Copy(robot, OWN)); the alliance "
     "scoring it names it bare. The rule names Copy(state, OPPONENT): the state read as the other alliance reads "
     "it (ANY: either). Never a mirrored second state, never the bare state with an opponent's `within` (it "
     "selects nothing: `check` empty-within). 'De-score': a piece state 'not scored' (InState of the scored "
     "state, holds False) brought about, Causes(change=Copy(not scored, OPPONENT), within=(Copy(goal, OPPONENT),)); "
     "'one more foul for each piece de-scored' is its own row, PER_ITEM."),
    ("'has left its start zone at any point during the opening', 'at any time during' (a state that counts once "
     "it held at any moment)",
     "the state with its place as a condition, and its Award's CheckedAt(at=the period's end, any_moment=True): "
     "it is not lost when the robot comes back. Never an event with a ceiling of one."),
    ("'robots below the target that was hit', 'the robot on the bar under the lit lamp' (one item paired with "
     "another by position)",
     "one Thing per position for each side (the bar at each position, the lamp at each position, as the figure "
     "numbers or places them), an element state per lamp ('lamp k lit'), and an element state per bar that "
     "joins the pair ('bar k under a lit lamp': Observed.conditions InState Copy(lamp k lit, OWN)). Then ONE robot "
     "state that Touches any of those bar states (Touches.things lists all k) and ONE Award: the value is written "
     "once although the pairing is by position. Values that differ by position: one robot state per value. A "
     "value that depends only on the setting of the element the robot touches: `patterns setting`."),
    ("'hanging from a perch set high: 12; set low: 6', 'each team sets its bar high or low' (points by the setting "
     "or state of the element the robot is on)",
     "an element state per setting (Actor.ELEMENT, the element or its GROUPING bare in involves) and one robot "
     "state per value whose conditions Touch it: Touches(things=(Copy(perch set high, OWN),)) means a perch of its "
     "alliance that is set high, whichever copy. One Award per value. The state of an element the robot touches "
     "goes in Touches.things; of one it does not touch ('while its lamp is lit'), in InState."),
    ("'a crate counts in the lower bin only if it is not also counted in the upper bin' (a piece left out by "
     "another state of the same piece)",
     "in the piece state's own conditions: InState(robot=Tested.ACTOR, state=that other piece state, holds=False): "
     "the same piece. Never Touches (that is another piece in that state) and never a robot's InState."),
    ("'resting on the shelf, or held up directly by a crate that rests on the shelf' (one step of support)",
     "Touches(things=(the shelf, the piece state 'resting on the shelf'), support=Support.SOME): held up by any one "
     "of them is enough. `via` is for a chain ('directly or through other crates'). Never plain contact "
     "(`patterns supported`)."),
    ("'a robot controlling 2 or more crates', 'may not exit its dock holding more than 1 crate', 'two robots of "
     "the alliance on one perch' (a state defined by how many it has)",
     "a Measured condition in the state's own conditions: COUNT of the piece state 'controlled by the robot' per "
     "EACH_ROBOT least 2; for an alliance, COUNT of the robot state per EACH_ALLIANCE. 'At most 3 times per match' "
     "on such a state: a Limit OCCURRENCES. At an event ('when it exits its dock'): a Limit COUNT with InState of "
     "that robot event in its conditions."),
    ("'a driver presses the call button in the first 30 s of Main', 'if both alliances do it in that time' (an act "
     "or state that is only itself at a stated time, and is used only in that time)",
     "Observed.when = (that WINDOW Period,): at any other time it is not this achievement for anything that uses it "
     "(thresholds, stores, conditions); `score` refuses a log listing it elsewhere. 'Both alliances each': a "
     "CountAtLeast of it, at_least 1, whose=EACH_ALLIANCE. Never a 0-point Award, never InState of the other "
     "alliance. Award.during stays the credit periods of points. Ask when its users are checked: a state named "
     "by one checked later ('a partner pushed in the closing window', the perch checked at the end) is ever_in."),
    ("'a partner pushed by an opponent in violation of rule N', 'a robot that has tipped over', 'was contacted "
     "during the closing window' (a state that counts once it has held, used by a state or rule checked later)",
     "the state's conditions (what rule N forbids, from this robot's side: its own place and contact, Touches "
     "Copy(robot, OPPONENT) via the pieces rule N names) and Observed.ever_in = rule N's periods (every phase when "
     "it binds all match): from its first moment there it holds to the end. Never `when` (only then: `check` "
     "reports dead-at-check), never no time (only now), never a state with no conditions (only words). Rule N "
     "with cases (A or B): one such state per case, all of them on the list that names it (any one is enough). "
     "A case on where the other robot is: `patterns contacted by`."),
    ("'the bar is inside the ring', 'the post passes through the piece', 'the post is inside the volume of the "
     "piece' (an element inside a piece)",
     "the piece state's InZone(part=the kind, PARTLY_IN, the element's own space): a VOLUME Zone part_of the "
     "element (one per member when the element is a GROUPING). A solid piece overlaps the space only around it."),
    ("'crates still in their starting place', 'dropped by the feeder and not yet touched anything else', 'never "
     "touched the floor', 'not held up by a robot of its alliance' (only some pieces of a kind)",
     "a piece state: an Achievement with Actor.PIECE, Observed.involves = the piece kind (its place and contact "
     "in its conditions: `patterns not touching`). Name it in "
     "Touches.things (contact), Causes.change (an effect), as a Limit's subject (how many: COUNT of it) or "
     "in Observed.involves (a score that counts only such pieces), through Copy when the pieces belong to each "
     "alliance (whose pieces). Never a Thing part_of the piece; never a label."),
    ("'anything outside the area in which they started', 'a loader who started in the side station', 'the zone "
     "from which it started'",
     "a PERSON (or ROBOT) state per starting area, defined by its place at the start: conditions InZone(ACTOR, the "
     "role, ENTIRELY_IN, Copy(area, OWN)) and Observed.decided_at Instant(0), so it still holds after the person "
     "leaves; one Requirement per area with condition InState(ACTOR, that state) and demand Touches things=() "
     "excludes=(Copy(area, OWN)). Never the present place alone: the rule would stop binding as it is broken."),
    ("'a robot that is pinned', 'a pinned opponent', 'an opponent held up by a partner' (the tested robot is the "
     "one another robot's state acts on)",
     "InState of the state the other robot holds, through Copy, seen from the tested one: 'pinned' is "
     "Copy(pin, OPPONENT) (robots of its other side pin it; the pin's involves names Copy(robot, OPPONENT)). One "
     "definition: never a second 'pinned' state, never Touches of the pinning robot (contact is not being held)."),
    ("'may not be held up by a partner' (a forbidden state)", "MUST_NOT with demands=(InState(...),)."),
    ("'may not pin for more than 5 s'", "Limit DURATION on the state."),
    ("'a pin in excess of 20 s also earns a card' (another rule or a note gives a further cost at a higher "
     "number on the same amount); a note: 'egregious examples: holding 6 crates at once'",
     "a second Limit on the same subject and measure, with the same per and conditions, citing that rule or "
     "note, with that cost: both Limits are charged when both are broken (`cost` names the other; `check` "
     "accepts it). A number the note calls approximate ('about 4 times') stays with the trigger and the quote."),
    ("'it intentionally pushes a crate to where it wants it' inside a DEFINITION of a state (intent that makes "
     "the state, not one that excuses a break)",
     "the state's typed parts as its conditions (the contact: Touches), judged_by OFFICIALS; 'intentionally' is "
     "the officials' to see and stays in the quote. A definition with 'A, or B' cases is a union state first "
     "(`patterns itself`), or one Touches listing what is touched. Never an allowance: nothing is excused."),
    ("'bumpers completely above the low bar', 'entirely higher than the perch' (a part above a thing)",
     "a Zone for the space above the thing (part_of what holds it) with a Dimension BOTTOM_ABOVE 0 from the "
     "thing's top surface (a FEATURE 'top of the bar' when the sources name the top, else the thing itself, "
     "logged as a reading), and InZone ENTIRELY_IN that Zone; 'partly above': PARTLY_IN."),
    ("'the carpet', 'the floor of the field', 'off the ground' (the surface robots drive on, as a thing touched)",
     "a FIXED_STRUCTURE Thing part_of the FIELD ('not contacting the carpet': Touches it, touching=False); a "
     "height above it is Datum.FIELD_CARPET."),
    ("'deliberately', 'intentionally', 'in an attempt to', 'as officials see it' (intent or purpose)",
     "Allowance.UNINTENDED in the rule's `allowance`: unintended breaks are excused. A sibling part 'whatever "
     "the intent' lists no such word; 'intentionally or recklessly': Excuse(all_of=(UNINTENDED, NOT_RECKLESS)). "
     "Never a robot state for intent."),
    ("'touching only robots that themselves earn perch points at any level' (a state defined through other "
     "states of its kind: robots that qualify for any of them)",
     "one state for the union (an Achievement citing the rule), written first; the other states' rows name it. "
     "Rows point only at rows already made, so a state never lists its siblings. The union's conditions hold "
     "what every case shares ('touching any of the three bars': one Touches listing them, via partner robots; "
     "the 'only contacting A, B, C' list, once, with ThisState for 'another robot that qualifies'), so a count "
     "per bar can test it; each case is InState of the union (holds True) plus only what differs (its own bar), "
     "never the shared list again. Cases that differ in KIND (a place in one, support in another): the cases "
     "first, the union one AnyOf of InState of each (`patterns any of`): 'what they share' decides cases wrongly."),
    ("'may touch another robot that is itself perched', 'another robot that also earns these points' (a state "
     "defined through others in that same state)",
     "ThisState in the state's own only-contacting list: Touches(things=(), excludes=(..., ThisState(side=ANY)), "
     "touching=False); OWN for 'a partner that itself qualifies'. With cases, the union holds it (one list). A "
     "row cannot name itself, so ThisState stands for it; never Copy(robot, ANY) (any robot at all) nor words."),
    ("'the nearest shield (with regard to the bar used)', 'only the face beside the bar it hangs from' (what may "
     "be touched depends on which copy of another element is used)",
     "a Thing per position; one robot state per position k, 'held up by bar k and touching a part of another "
     "position' (Touches the bar k, support SOME via partner robots: a robot on the bar through a partner uses it; "
     "Touches any of the other positions' parts); the scoring state holds each of them False (InState, holds "
     "False). No value per position, and 'a single bar' falls out of the same states."),
    ("'a partner robot that is perched', 'touching a partner pushed in violation of a rule' (a state of another "
     "robot of its alliance, touched)",
     "Copy(that robot state, OWN) in Touches.things (or excludes): OWN for a robot state means robots of its "
     "alliance in that state. 'In violation of rule N', checked later: that state has Observed.ever_in "
     "(`patterns violation`)."),
    ("'no more than 1 crate at a time; crates in the bin it nudges while placing another do not count' (pieces a "
     "count leaves out)",
     "the Limit's `excludes` names that piece state (through Copy when the pieces belong to each alliance): "
     "pieces in it are not counted."),
    ("'may not block more than 3 crates', 'more than one bar at a time', 'exactly one of its perches', 'one and "
     "only one of its perches', 'contacting a single bar'",
     "a Limit COUNT per robot: on a piece state ('crates it blocks': subject Copy(state, OPPONENT) for 'opposing "
     "crates') for pieces, on a robot state (bare) for itself. A robot's contact state ('touching a perch of its "
     "alliance') holds once per copy touched, so in a state's own conditions 'exactly one' is a Measured "
     "COUNT of it per EACH_ROBOT, least 1, most 1 (`explain Measure.COUNT`)."),
    ("'robots acting as a pair may not wall off ...' (a group of robots as the one that breaks it)",
     "a Requirement on the robot (each robot taking part breaks it; the cost's `whom` as stated) with the joint "
     "act as a robot state ('closing off with a partner') and the condition Measured COUNT of that state per "
     "EACH_ALLIANCE, least 2. 'Together, as officials see it' is judged; 'one robot alone is no violation' "
     "follows from the count."),
    ("'excessive includes holding 3 or more crates' (examples of a trigger word in a note)",
     "the tier's trigger stays the rule's word (OTHER_STATED 'excessive', or EGREGIOUS for 'egregious'); an "
     "example with its own number may also be a second Limit with that cost (`patterns egregious`); "
     "'greater-than-momentary' in it is Trigger.LONGER_THAN_MOMENTARY on that tier, never the seconds again."),
    ("'may not REPEATEDLY catch or score ...' (the first time is legal)",
     "a Requirement (or Limit) whose only tier has applies_if=(Trigger.REPEATED,): one occurrence costs nothing; "
     "COUNT is 'at once', never 'over the match'."),
    ("numbers inside a definition ('pinned until 2 m apart', 'level: within 3 deg', 'a toss that lands within "
     "1 m of the robot')",
     "a Dimension of the Achievement ('moved 2 m': TRAVEL, from where it was when the state naming it began; "
     "'apart from each other': DISTANCE, reference Tested.OTHER_ROBOT; 'from the robot' in a robot's or piece's "
     "state: the robot bare, the one in it or that robot)."),
    ("a state of a field element ('its perch is level', 'the bin is full', 'the gate is open', 'the rail is "
     "damaged', 'spare crates, meaning the tray is full')",
     "an Achievement with Actor.ELEMENT, the element bare in Observed.involves (a GROUPING for 'any field "
     "element'). Where it is used, whose copy: InState(robot=Tested.ACTOR, state=Copy(gate open, OWN)) for 'while "
     "its gate is open' (OPPONENT for the other's; a SHARED element's state bare); Touches.things when the robot "
     "touches that element ('on its perch while the perch is level': Copy(perch level, OWN)); Causes(change=...) "
     "for 'may not damage'; a Limit's subject for 'held open at most 5 s'. A capacity the sources state: a "
     "Measured COUNT in its conditions; one they never state stays in its words (officials judge 'full')."),
    ("'only while all its bins are full', 'only if it led the opening', 'not while boosted' (a scoring definition "
     "that needs a state of the scorer or its alliance, or its absence)",
     "Observed.conditions = (InState(robot=Tested.ACTOR, state=that state, holds=True or False),); `score` refuses a "
     "log that pays it without the state. 'If the other alliance led': the same state, holds=False, when only one "
     "alliance holds it (Observed.one_alliance). Never the state in involves. Pieces picked by their state ('not held up by its own "
     "robots') are a piece state in involves."),
    ("'worth 4 while boosted, 3 otherwise' (one action worth more while a state holds)",
     "one Achievement per value, each with the state in `conditions` (holds True / holds False), each with its "
     "Awards; the log lists each occurrence under the one that held."),
    ("'boosted for 8 s or until 3 crates are scored, whichever comes first' (a state with two ends)",
     "the state (an Achievement) with a Dimension DURATION most 8 s; the scoring event it counts has a Dimension "
     "OCCURRENCES most 3 whose reference is Copy(state, OWN). Both ends are numbers in the definition, not Limits."),
    ("'must have 2 crates stored to start the boost; starting it uses them', 'stores at most 2 at a time', 'a crate "
     "used for the bonus no longer counts toward the boost', 'crates put in during the boost are not stored' "
     "(items collected, then spent)",
     "a Store (holder ALLIANCE or ROBOT), written after what fills and uses it: `fills` the event that puts one "
     "in, `most` 2, `used_by` a Use per achievement that spends (the boost 2, the bonus press 1; a state uses its "
     "count each time it begins). What does not count while a state holds is its own event with the state in "
     "conditions (holds False), and only it fills. `score` refuses a log that uses more than it filled."),
    ("'more than three times in a match', 'no more than 4 times per match' (a count over time, not at once)",
     "a Limit OCCURRENCES (how many times it begins) on the state or action, over the Limit's `when`, per its "
     "holder; a note that calls such a count 'excessive' with a card is a further Limit with the card."),
    ("'by initiating contact', 'the robot that starts the contact', 'regardless of who initiates contact'",
     "who began a contact is the officials' to see: a judged robot state ('initiating contact with an opponent', "
     "its contact typed: Touches Copy(robot, OPPONENT)) in the rule's conditions (InState, holds True). Not an "
     "Allowance (it excuses nothing); 'regardless of who initiates' adds no row: the contact alone binds."),
    ("'the alliance that scores more in the opening' (a comparison of the two alliances the field system "
     "decides, ties broken at random)",
     "an alliance state Observed, judged_by FIELD_SYSTEM, one_alliance=True (`score` refuses a log where both "
     "hold it); rows that depend on it name it in Observed.conditions."),
    ("'crates in an open bin' at or above a threshold, where which periods a bin is open in depends "
     "on a state ('open in rounds 2 and 4 for the alliance that led the opening, 1 and 3 for the other')",
     "the scoring event once per case of the state (its conditions: the state held / not), with an Award per "
     "active period of each case (no Award where the bin is closed), and ONE threshold whose CountAtLeast "
     "counts all those Awards: each counts only occurrences in its periods. Never one threshold per case (the "
     "same number written twice)."),
    ("'a second display may also be fitted', 'X may be fed through Y' (a rule that only permits)",
     "it loosens another rule: a member of that rule's allow-list (ONLY_THESE), or an `excludes` of the "
     "prohibition it eases, each citing both rules. Nothing on its own: no row demands anything."),
    ("'... except loads fed through the splitter', 'except crates it is handing back' (pieces "
     "or parts a Requirement leaves out by their state)",
     "the Requirement's `excludes`: a piece or part state, through Copy (its part_of or a Thing part_of the "
     "splitter if what it is part of tells them apart)."),
    ("'an honest attempt to put the extra crates back in play at once is an exception' (an exception for an act "
     "the officials judge, about the pieces it moves)",
     "a piece state 'crates being put back in play at once' in the Requirement's `excludes`; how honest and how "
     "quick are the officials' to see, in the quote. Not an Allowance: the act is left out, not excused."),
    ("'pushing scored crates on the low shelf while placing another is an exception', where 'scored' itself needs "
     "'not touching a robot of that alliance' (the excepted act undoes the state the exception names)",
     "a piece state for the place alone ('on the low shelf'), written first; 'scored on the low shelf' is InState "
     "of it (holds True) plus the contact condition; the exception names the place state (`excludes`). The place "
     "is written once; 'while placing another' is the officials' to see."),
    ("'X, unless in zone Z, then Y'", "two Limits with complementary conditions (NOT_IN Z / PARTLY_IN Z)."),
    ("'a robot may not: A. ..., B. ..., C. ...', 'may not do any of the following', 'A. grabbing, B. grasping, "
     "C. attaching to, D. suspending from' (lettered acts, each forbidden)",
     "one Requirement (or Limit) per item, ids ending -a, -b, -c, each citing the rule: the demands of one row must "
     "all hold together. Items that differ only in nouns ('may not touch A, B or C') stay one row, the nouns in one "
     "Touches. A demand types only what the words forbid: support HANGING for 'suspending from', Causes for "
     "'damaging'. Acts officials alone tell apart ('grabbing', 'grasping', 'attaching to', 'becoming entangled "
     "with') have NO demand: the contact each needs is in `conditions`, the label names the act in the manual's "
     "word (`patterns grab`; two rows with one label are refused as a duplicate)."),
    ("'only drivers may steer it; a loader may press the pause key' (an allow-list member allowed only in one "
     "act)",
     "Must.ONLY_THESE whose involves lists the drivers and a PERSON state 'loader pressing the pause key' "
     "(Copy(state, OWN)): a state on the list allows only what is in that state."),
    ("'... robot touching its perch or held up by a partner touching it' (protected cases joined by 'or')",
     "one row per case: the same rule written twice, each with its own conditions."),
    ("an exception for one situation only ('a momentary reach over the line', 'a momentary action causing only "
     "slight movement', 'unless due to flex, within 1 in. of the frame', 'X is an exception to this rule')",
     "a state of its own: complementary rows split by an InState or InZone condition, or a condition holds=False."),
    ("'momentary and inconsequential', 'inconsequential', 'inadvertent, momentary and inconsequential', 'unless for "
     "safety', 'contact meant to be helpful', 'momentary and gaining nothing from it' (excused breaks)",
     "`allowance` lists alternatives, any one excuses: a quality alone (Allowance.SAFETY), or qualities joined by "
     "'and' in an Excuse ('momentary and inconsequential, or for safety': (Excuse(all_of=(Allowance.MOMENTARY, "
     "Allowance.INCONSEQUENTIAL)), Allowance.SAFETY); 'inadvertent' is UNINTENDED). Empty: none."),
    ("'may not intentionally or recklessly damage' (forbidden when meant, or when careless of a plain risk)",
     "allowance=(Excuse(all_of=(Allowance.UNINTENDED, Allowance.NOT_RECKLESS)),): only a break that is neither is "
     "excused."),
    ("'unless granted permission by the head official', 'with express permission of an official'",
     "Allowance.PERMITTED in the `allowance` list."),
    ("'no penalty if it was damaged in play and gained nothing from it', 'unless due to damage'",
     "Excuse(all_of=(Allowance.DAMAGE, Allowance.NO_ADVANTAGE)) in `allowance`; damage alone, with no clause about "
     "gaining nothing: Allowance.DAMAGE."),
    ("'... except if damaged, and then only within 1 in. more' (an exception with a number of its own)",
     "two Limits that both apply: the stated bound with Allowance.DAMAGE, and the looser bound (stated + 1 in.) "
     "with no such excuse."),
    ("the only stated cost is 'at risk of violating' a rule that is out of scope",
     "the in-scope row has no consequences; the reading log says which rule carries the cost."),

    # costs
    ("'minor. If repeated, major', 'minor. Major if repeated'", "tier 0 minor; a REPLACE tier, major."),
    ("'minor, plus major if repeated', 'warning, plus a card if again', 'major; if contact, an additional major' "
     "(a cost given as well, once its trigger holds: 'plus', 'and', 'an additional')",
     "tier 0 the first cost; an ADD tier with only the added cost and its trigger. Never the first cost restated "
     "in a REPLACE tier: the word adds."),
    ("'minor, and for every 3 s not corrected, a major' (a cost from the start and one that repeats)",
     "ONE tier with both Sanctions, the major with Every(3 s): both run from the violation, so no trigger and no "
     "second tier (`cost --seconds`)."),
)
from .patterns_play_extra import PLAY_PATTERNS_TAIL

PLAY_PATTERNS = PLAY_PATTERNS + PLAY_PATTERNS_TAIL
