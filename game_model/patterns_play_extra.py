"""Continuation of PLAY_PATTERNS extracted from patterns_play.py."""

PLAY_PATTERNS_TAIL: tuple[tuple[str, str], ...] = (
    ("'spoken warning. If again, a card'", "tier 0 warning; a REPLACE tier, the card."),
    ("'If it happens again at the event, a card' / 'If it happens again in a later match, a card' (subsequent "
     "offenses, at the event or only across matches)",
     "Trigger.LATER_OFFENSE (any later violation) / Trigger.LATER_MATCH (only once it happened in an earlier "
     "match; repeats within the first match do not escalate)."),
    ("'the match won't start until fixed. If not a quick fix, disabled'",
     "tier 0 MATCH_HELD; a REPLACE tier NOT_QUICK_FIX, DISABLED (given instead of waiting)."),
    ("'major and a card. If ..., major and a second card'", "a REPLACE tier restating the whole cost."),
    ("'minor. If egregious, a card', 'minor. If repeated, disabled'",
     "an ADD tier: a card or disabling on top of a points penalty."),
    ("'If before the match, ... If during the match, ...' (no plain cost)",
     "one tier per time, each with its `when`; REPLACE unless the pair rule above says ADD."),
    ("'If continuous or repeated'", "one tier whose applies_if lists both: triggers are alternatives."),
    ("'If during the match', 'If before the match', 'During the closing window, ...'",
     "the tier's `when`: Stage.WHOLE_MATCH, Stage.MATCH_START, or the period."),
    ("'may not be switched on before or after the match', 'for 10 s after the match ends'",
     "when=(Stage.MATCH_START, Stage.AFTER_MATCH); a stated stretch after the end is a WINDOW Period."),
    ("'major if it scores a crate', 'if the reach scores a piece'", "Trigger.IT_SCORES."),
    ("'major if it was strategic', 'if done to gain an edge', 'also if it blocks or helps a crate score'",
     "Trigger.GAINS_ADVANTAGE; 'blocks or helps a score' adds alternatives Causes(change=that scoring state, "
     "prevents=True) and Causes(..., prevents=False). 'Strategic, including if it hinders or helps a crate "
     "score' (an example of the edge, not another case): GAINS_ADVANTAGE alone, the example in the quote. 'If it "
     "happens again and gains an edge' (two facts joined by 'and'): one AllOf (`patterns and again`)."),
    ("a rule's own 'if repeated, a card' and another rule's 'a card for breaking any rule again' (a CostOnRules)",
     "both stand, as the manual states them: `cost` shows the rule's tiers and then the CostOnRules tiers, and "
     "both cards may be given. Never drop one to avoid the double."),
    ("'major if contact with an opponent robot', 'if either robot is touching its perch', 'if the reach leaves "
     "it sealing off a goal', 'if the violation lets it reach its perch', 'if it occurs in the "
     "opponent's zone' (a fact about the violation that raises its cost)",
     "a typed alternative in the tier's applies_if, as a Requirement would demand it: Touches (Tested.ACTOR, or "
     "OTHER_ROBOT for the other robot involved; 'either robot': one Touches each), InState of a robot state the "
     "rule describes (an Achievement of its own, citing the rule), Causes for an effect, InZone for a place. "
     "`cost --holds N` says it held. OTHER_STATED only when none of these can say it ('the official sees a "
     "hazard'); an official's choice is the tier's officials_choose."),
    ("'may also get a card, at the head official's choice', 'at the discretion of the head official', 'If it "
     "happens again and the head official so decides, a card' (a cost an official may choose to give)",
     "the tier's officials_choose=True; what must hold besides stays typed: a trigger (REPEATED), a Touches or "
     "InZone ('climbing on the perch, and the official gives a card': applies_if the Touches). `cost --holds N` "
     "says the official chose it. Two facts joined by 'and' with no choice: one AllOf of them."),
    ("'the head official may give either card'", "one tier per card, each officials_choose=True, REPLACE."),
    ("'breaking any rule again may earn a card', 'a card for repeating any rule' (a cost on every rule, stated "
     "once)",
     "a CostOnRules with rules=() (every rule): a tier per card the official may choose (REPLACE among themselves, "
     "trigger REPEATED, officials_choose=True), added to each rule's own; `cost` lists them after the rule's tiers. "
     "Behavior the rule forbids on its own ('extreme conduct the rules do not list') is also a Requirement."),
    ("'at match setup every build rule must still be met' with its own cost ('the match is held; if not a quick "
     "fix, disabled')",
     "a CostOnRules listing those rules (written after them: rules=rule_rows(globals(), 'X1'), every Limit and "
     "Requirement whose own rule, its first numbered rule, starts so, nested or not; the rows of the rule that states "
     "the cost stay off it, since they carry its tiers as their own, and so do a row of another rule citing one only "
     "for its bound and rules of a section the words do not name (inspection)), tiers with "
     "when=(Stage.MATCH_START,): held, then a REPLACE tier NOT_QUICK_FIX, DISABLED. A further cost the rule gives "
     "only for breaking those rules ('if a robot not meeting part B plays, a card') is a tier of this CostOnRules, "
     "never of the stating rule's own rows."),
    ("'minor per extra crate', 'minor per crate'", "Times.PER_ITEM_OVER_LIMIT / Times.PER_ITEM."),
    ("'2 majors', 'two technical penalties'", "the same Sanction listed twice in the tier's `effects`."),
    ("'major for crossing the line; one more major for each contact with an opponent while across' "
     "(each contact, not each item)",
     "two rows citing the rule: the crossing with its major, and a second row whose demand is the contact "
     "(MUST_NOT Touches an opponent, the first rule's place as its condition), costing the additional major "
     "ONCE: each contact is one violation of it. Never a tier on the first row (that charges the crossing "
     "again) and never PER_ITEM (items, not times). 'Major. If contact, an additional major' for the same act: "
     "an ADD tier with the additional major."),
    ("'plus another major for every 5 seconds'", "a Sanction with Every(5 s)."),
    ("'is awarded / considered to have X'", "a Deem naming X's Award (so its credit period), in an ADD tier."),
    ("'the contacted robot, and any robots touching their perch when the violation occurred'",
     "one Deem per group; the second has at_violation conditions on Tested.RECEIVER."),
    ("'all perched robots at the end are considered steady'", "a Deem with among = the perched Achievement."),
    ("'considered perched, and all perched robots are considered steady' (one effect builds on another)",
     "Deems for the perch award to each group, plus a Deem of the steady award with among = perched: robots deemed "
     "perched by the same violation count."),
    ("levels of one state where a robot earns only the best one",
     "a Cap per robot, most 1 item, over their Awards: it keeps the best, so a deemed higher level replaces."),
    ("'not eligible for', 'ineligible', 'does not count'",
     "a Cancel (which=WHOLE_MATCH), one per whom, in an ADD tier; 'for the rest of the match': FROM_VIOLATION "
     "(what was earned before it stands). 'Ineligible overrides points awarded by other rules': the Deems those "
     "rules give have regardless=False, so the Cancel wins."),
    ("one rule awards an alliance something ('the opponent is awarded the bonus') and another makes it "
     "ineligible for it, and the manual does not say which wins",
     "write each as it says: the Deem's regardless is True only where its rule says 'regardless' (or 'even if "
     "ineligible'), so here False, and the Cancel applies by that field's meaning. No reading line and no "
     "Dispute: the two rules do not disagree, the field orders them."),
    ("'a robot awarded the bonus because of rule N', 'an alliance deemed to have ...' (a deemed award used as a "
     "condition, often in a glossary)",
     "an alliance state (Actor.ALLIANCE, Observed, judged by the officials, no conditions: the log lists it "
     "when the officials deemed it) 'awarded X because of rule N', citing rule N, and where a robot state needs "
     "it, a robot state with InState of it (its alliance's state). No match-level condition: the Deem is given "
     "only where its own tier gives it."),
    ("'crates scored as a result are negated'", "a Cancel with which=RESULTING: only what this violation produced."),
    ("'only the costliest penalty'", "an Exclusive. 'Forced violations cost nothing': a Waive."),
    ("'a card for the alliance'", "a Sanction whom=VIOLATING_ALLIANCE, when the rule itself says so."),
    ("'a second warning card in a match becomes a disqualifying card', 'warnings count toward a worse card', "
     "'one more card in the same match' (penalties of one kind adding up within one match, from any rules)",
     "an AddsUp: penalty the warning card, count 2, becomes the disqualifying card, per EACH_TEAM, levels the "
     "match levels it is stated for. Never Trigger.REPEATED (the same rule again) nor a CostOnRules (it would hang "
     "a card on rules that give none). A match log lists each card as given; `score` converts the second and "
     "disqualifies; `cost RULE --earlier pen.card` shows it. Cards carried into LATER matches stay in the quote."),
    ("'in playoff matches cards go to the whole alliance; two cards to an alliance disqualify it'",
     "a second AddsUp, per EACH_ALLIANCE, levels (PLAYOFF,); the first one is then (QUALIFICATION,). The rules' "
     "own Sanctions stay VIOLATING_ROBOT: a disqualification in a playoff match already costs the alliance."),
    ("'if both alliances are disqualified, the one whose card came first loses the match'",
     "nothing to write: PenaltyEffect.DISQUALIFIED says it, and a match log names the first "
     "(first_disqualified); the sentence stays in the quote of the AddsUp's or the penalty's Source."),
    ("'if a robot that does not meet part B plays the match, a disqualifying card' (a cost once the violation "
     "goes on into the match)",
     "a tier with when=(Stage.WHOLE_MATCH,) on the rule whose time is MATCH_START: the violation lasting into "
     "the match. `cost --at WHOLE_MATCH` gives it."),
    ("'likely to escalate to cards' (advice in a note)", "not a cost; leave it in the quote."),
    ("'behavior will be discussed with the team' (the only stated cost), 'be civil', 'do not ask others to lose'",
     "a conduct rule: its Source is Coverage.OUT_EVENT."),
    # scoring and setup
    ("pieces sitting in scoring places; points removed and restored by later play",
     "an Observed STATE checked at the end, credited to the period the sources credit it to."),
    ("a value listed under one period only", "one Award for that period: every occurrence is credited to it."),
    ("named stretches of a phase with values of their own (rounds, a closing window)",
     "WINDOW Periods, and Awards whose `during` names them."),
    ("'a 2-second pause between the phases'",
     "a PHASE with Control.NO_CONTROL on the match clock; the match end counts it."),
    ("a state checked at a moment no sentence gives", "CheckedAt.at the end of its award's last credit period."),
    ("'each team picks the height of its perch bar before the match' (a choice about a field element)",
     "the options are FEATUREs or Dimensions. When points depend on the choice ('6 on the low bar, 12 on the "
     "high'): an element state per option ('bar set high', Actor.ELEMENT) that the scoring state Touches "
     "(Touches.things=(Copy(bar set high, OWN),)): one state and one Award per value, whichever copy the robot is "
     "on (`patterns setting`); otherwise the choice stays in the quote."),
    ("'a crate taken out of the tray loses the points of the cheapest crate in it; put back, the dearest first' "
     "(which period a piece is credited to)",
     "the match log's credit periods: the log lists each piece still counted under the period the rule credits "
     "it to; the rule stays in the quote of the award's Source. No row works it out."),
    ("'robots acting as a team may not wall off the bin' (an act of several robots)",
     "a Requirement on the robot (each robot of the group breaks it), MUST_NOT with the effect as Causes (an "
     "element state 'walled off'); 'acting as a team' is the officials' judgment, in the quote."),
    ("'parts shed onto the floor', 'a mechanism that drops off the robot' (a detached part's place)",
     "a part state 'detached' (Actor.PART, the part bare in involves) and MUST_NOT Causes(change=Copy(state, OWN), "
     "within=(the field,)): where the change happens is `within`, not a Zone in the state."),
    ("'cannot drive for about 20 s' in one rule's box, 'cannot drive' with no time in another",
     "where the sources give the time: a robot state with a DURATION Dimension, in the tier's applies_if; where "
     "they give none: Trigger.OPPONENT_CANNOT_DRIVE. Never carry a box's number to a rule that does not give it."),
    ("ten part numbers for one motor kind, too long for a label",
     "the label is the kind's name ('motor kind M1'); the part numbers stay in the quote. A Thing per part "
     "number only when a rule tells them apart. 'Two diameters' of one piece: a FEATURE per place measured "
     "('outer edge', 'hole'), each with its DIAMETER."),
    ("'controllers must be unplugged or left on the shelf before the start' (a demand met either of two ways)",
     "a Requirement with no `demands` (all must hold), the ways in the quote, its cost; not `patterns qualities`."),
    ("'counted up to 4 s after the timer shows 0 following the first phase' (a grace)",
     "an EVENT: CountedUntil(until=end + 4 s); a STATE checked later: CheckedAt(at=..., reached_by=end + 4 s)."),
    ("a grace that runs into the next period (counted until 24 s while the next phase began at 20 s)",
     "CountedUntil on the first period's award; the match log lists each occurrence under the period the sources "
     "credit it to (when it was released or seen), never split by the clock."),
    ("credit by the color of the piece or goal, whoever scored", "Actor.ALLIANCE."),
    ("what an alliance's scoring event or state concerns ('a crate entering its bin', 'crates of its color')",
     "Observed.involves (Copy(crate, ANY), Copy(bin, OWN)); a robot's place and contact are its conditions "
     "(`patterns fully beyond`)."),
    ("'points for each additional robot', 'per robot past the first on the bar' (points per counted item beyond a "
     "number)",
     "the alliance state 'more than 1 robot on one bar' (a Measured COUNT of the robot state per (EACH_ALLIANCE, "
     "bar), least 2) and ONE Award with each_beyond=Count(1): 2 robots earn it once, 3 twice. The log gives "
     "`counted` (3). Never a second state for the third robot, never the count only in words."),
    ("'at least 10 perch points and at least 2 perched robots', 'every robot left its zone and at least 1 crate "
     "in Opening' (two thresholds joined by 'and')",
     "one threshold Achievement for each, and the bonus a CountAtLeast of both with at_least 2 ('or': 1). InState "
     "takes observed states only, so never a state with InState of the thresholds."),
    ("'at least 7 crates on each level', 'on each of 3 levels', 'in every bin' (one number applied to several "
     "separate counts, then how many of them reach it)",
     "ONE CountAtLeast over the separate counts (one entry per level: its achievement or award) with each=True "
     "and at_least 7: it occurs once per entry that reaches 7. The bonus is a CountAtLeast of it, at_least 4 "
     "(every level), `instead` 3 if the other bonus is reached. Never 7 written once per level: `check` reports "
     "it (repeated-threshold). Never a made-up level Thing no piece is tied to."),
    ("'more than 1 robot held up from a single bar', 'robots on the same perch' (robots counted per copy of a "
     "thing)",
     "a Measured COUNT of the robot state per (EACH_ALLIANCE, that Thing): a robot in the state is on the copy "
     "its state's Touches names (directly or via). The Thing has a copy per bar (copies 3), or is a GROUPING "
     "of the bars written as positions; the state holds once per bar; 'points for each robot beyond the first' "
     "is its Award's each_beyond (`patterns additional`)."),
    ("'every robot that plays (not bypassed)', 'all robots not sitting out left the zone' (a threshold on every "
     "robot, some left out)",
     "a robot state 'left the zone and not bypassed' (InState of the state, InState of 'bypassed' holds False) "
     "and a CountAtLeast of it and of 'bypassed', at_least the robots per alliance: each robot counts once (a "
     "bypassed robot pushed out of the zone is not counted twice): 2 left + 1 bypassed = 3."),
    ("'a crate scored in Opening still counts toward the bonus after it is knocked out and its points removed'",
     "a separate EVENT Achievement ('scored in the opening') that the threshold counts, beside the STATE that "
     "earns points."),
    ("a credit that is neither match points nor ranking points ('every team earns 1 assist credit', a cooperation "
     "point that ranking sorts by)",
     "an Award whose value is OtherCredit; `score` keeps it apart, for each team."),
    ("a value the sources give per kind of event ('12 at championship events', a table with a column per kind "
     "of event)",
     "an EventKind row per kind the sources name, and one for the rest ('other events', citing the same "
     "source) when the general value has no name of its own: a match log at an ordinary event names it "
     "(MatchLog.events), since a log naming no kind gives no number for a value that differs by event. The "
     "threshold's `at_least` holds the general value and `instead` an OtherThreshold per other kind (the last "
     "that applies wins); a Supply, Limit or Requirement that differs is one row per value, each with its "
     "`events`."),
    ("'events held in country Z must use the other link' (a rule by where the event is held)",
     "an EventKind for those events and one for the rest ('events held elsewhere'), one row each with its "
     "`events`; `robot --event` picks them."),
    ("'the threshold may be higher at championship events', 'requirements may increase' (no number given)",
     "an OtherThreshold with at_least Blank.NOT_STATED and those events: no number is given there, and `score` "
     "still gives match points (the general number is not a number for those events). Only where the sources "
     "print a number for those very events and add 'may increase' does that number stand: a later change is a "
     "later release, not a row. Two numbers and no word on which may rise: "
     "NOT_STATED on each threshold of that achievement at those events. A staged total that 'may be raised to "
     "400': a second Supply total least the usual, most 400, Choice.EVENT_DECIDES, with those events; the usual "
     "total lists the other kinds, and the stated shares draw from it."),
    ("'cubes score on cube places, cones on cone places', values that differ by piece or place",
     "one Achievement per piece kind (or place) that scores differently or only in some places, each involving "
     "just its own pieces and places: which piece scores where is in rows, never only in the quote."),
    ("'any of the 4 not preloaded', 'the rest'", "a Supply with share_of the total (a share of a share is fine)."),
    ("'1 of either kind', 'stage 4 pieces of their choice'",
     "a Supply of a GROUPING of the kinds; a fixed number of chosen kinds is least = most, Choice.FIXED."),
    ("'staged by the opponent's wall', 'start in the opposing alliance's dock'",
     "a Supply with at=Copy(the place, OPPONENT), seen from the owner named by `whose`."),
    ("'their pieces may not be handed to opponent robots'",
     "a Route (moved_by the role, to_place Copy(robot, OPPONENT)) and a Requirement MUST_NOT involving that Route."),
    ("'if the teams choose nothing, ...'", "a Supply with chosen=Choice.DEFAULT, share_of the kind's total (not the choice)."),
    ("'if fewer than 2 loaders, a helper stands in'",
     "a Limit COUNT for the number guaranteed, plus a Requirement for the substitution."),
    ("'crates may only be brought onto the field by a loader', '... only through the hatch' (the only legal way)",
     "a Route per allowed way (moved_by, from, to, `through` the hatch, during) and a Requirement "
     "Must.ONLY_THESE with involves = those Routes and among = the kind of piece they are for (the crate Piece). "
     "Two such lists for one actor ('crates only through the hatch'; 'balls only by a loader in the last 20 s') "
     "each name their kind, or each forbids the other's routes (`check` allow-list-kind)."),
    ("'half the crates go to each alliance' (pieces divided between the alliances at setup, that anyone may score)",
     "the Piece is SHARED; the division is a Supply per alliance (whose EACH_ALLIANCE, at its own place)."),
    ("a threshold or result checked after a grace ('counted until 5 s after the end')",
     "its Award is CheckedAt(at = the match end plus the grace): when the last occurrence it counts is credited."),
    ("two rules stating the very same bound; a rule restating a setup fact and adding a cost",
     "one row citing both sources only when every field but the sources would match, the cost too (`check` "
     "reports a duplicate); a different cost is a second row. "
     "A build rule (checked at inspection) and a play rule on the same amount (charged during the match) differ "
     "in `when`: two rows, each with its own time and cost."),
    ("'every rule in this chapter holds throughout the event' (a section's sentence that times its "
     "rules)",
     "each row of those rules has when=(Stage.ALWAYS,) and also cites the section's Source, so `todo` counts the "
     "section as entered."),
    ("a rule in scope points at a box or note inside a rule that is out of scope ('behavior as outlined in the "
     "box of rule 12')",
     "a Source of its own for that box (SourceKind.NOTE, key like 'rule 12 (box)', COVERED, its words in the "
     "quote), cited with the rule that points at it; the out-of-scope rule's own Source stays OUT_EVENT."),
    ("a note or box that disagrees with its own rule's text, or a number defined inside a note's example ('far "
     "from, i.e. more than 2 m')",
     "the disagreement: a Source of SourceKind.NOTE for the box (key 'X113 (box)'; `todo` never counts it as a "
     "rule) and a Dispute naming the row's own field ('test', 'consequences', 'allowance'), never a path. A "
     "defining number: a Dimension of the state or thing the word names, citing the rule."),
    # labels and readings
    ("a qualifier you would write only in a label ('still in its starting place', 'opposing', 'or later', 'who "
     "started there')",
     "never: a label names a row and never narrows a rule. Put it in a field: a piece or person state, Side, a "
     "Version bound, a condition. Labels are at most 100 characters; the full words go in the Source's quote."),
    ("a shaded note or box beside a rule that states a number, a cost or an example ('a pin over 20 s also "
     "earns a card')",
     "official text: enter what it states in rows citing that rule, with the note's words in the quote; the rule "
     "text wins only where the two conflict (a Dispute, HIGHER_AUTHORITY). Advice or 'likely to' stays in the quote."),
    ("a note says 'deliberately' or adds a number where its rule does not (the two disagree)",
     "the row follows the rule text; a Dispute on that field (`allowance`, `most`), HIGHER_AUTHORITY, naming both."),
    ("a glossary entry and the section that states the same rule list different items",
     "a Dispute about the row's field, followed and overruled the two Sources: Treatment.LATER_ISSUE when the "
     "revision marks or dates show which passage is later (follow it), UNRESOLVED when nothing does. A version "
     "number printed per section ('section 6, version 9'; 'glossary, version 2') counts that section's own "
     "revisions and never orders two sections. The row holds the section's reading; overruled_says the other's "
     "words; and, when UNRESOLVED, overruled_value the other's value typed as the field is (for a state's `test`, "
     "the whole Observed with the other list: replace(state.test, conditions=...)), so `score`, "
     "`robot` and `cost` give a result under each reading, marked DISPUTED, instead of refusing."),
    ("two sources disagree and the order of authority settles nothing ('UNRESOLVED')",
     "Dispute with Treatment.UNRESOLVED and overruled_value typed (`explain Dispute.overruled_value`): every "
     "calculation is worked under each reading and every result is reported. Leave it Blank.NOT_STATED only when "
     "no row can hold the other reading: then calculations touching the row refuse."),
    ("a section adds a condition its glossary entry leaves out ('and does not meet the criteria for perch "
     "points'), or a passage says less than another without saying otherwise",
     "no Dispute: both hold. The row has every condition either states (here InState of the perch state, holds "
     "False) and cites both Sources. A Dispute is only for values that cannot both be true."),
    ("one source that can be read two ways ('one per alliance' or 'one per team')",
     "enter the reading its words state most plainly and keep the quote; a Dispute is only for two sources."),
    ("a rule that mixes in event matter ('i.e. has passed inspection', 're-inspection may be required', 'this "
     "includes the event rules')",
     "the Source stays COVERED; rows hold the play, field and robot facts; the event part stays in the quote."),
    ("'a robot awarded the bonus because of a rule-N violation', 'a partner deemed perched by rule N' (a state "
     "that holds because a rule's consequence was given; often only in a glossary's other reading)",
     "a declared state of the one that received it (the robot's own state when the rule awards a robot, so a "
     "partner never counts as qualified; an alliance state when it awards the alliance; judged_by OFFICIALS, "
     "decided_at the moment it is decided, no conditions), citing the glossary and rule N, and, for an alliance "
     "one, a robot state that holds while its alliance holds it where a robot's definition needs it. A match log "
     "lists the deemed award itself with Happened.deemed_by (`explain Happened`). In playoffs, where rule N gives nothing, it is never "
     "declared, so the reading stays true at every match level. It types a Dispute's overruled_value."),
    ("'measured from the floor protection carpet', 'from the top of the field carpet' (a surface the field rests "
     "on, measured from)",
     "a Datum when `explain Datum` has the surface; otherwise a FEATURE Thing (part_of the field) for it and the "
     "Dimension's reference that FEATURE."),
    ("the match clock is stated in a later section than the field",
     "write the Game and Period rows first anyway (`check` needs them), citing the section that states them."),
    # out of scope
    ("badges and identification, who may fill a role, placement order, cards carried into later matches and "
     "cleared between rounds, a penalty applied to an upcoming match or retroactively to a past one, how "
     "inspection is run, being bypassed, when people may walk onto the field between matches",
     "the Source is Coverage.OUT_EVENT; no fact row cites it. A section that also says how cards add up WITHIN a "
     "match stays COVERED (`patterns second card`)."),
    ("'during an event, only work on the robot during pit hours', 'no work at the shop after load-in', 'get "
     "inspected before playing', 'any change must be re-inspected', 'present the robot powered off', 'a student "
     "must accompany the robot' (what teams do with the robot at an event, printed among robot rules)",
     "Coverage.OUT_EVENT, whatever section prints it: a rule is judged by what it governs. What the robot IS "
     "(parts, sizes, settings, materials, cost, who made its parts and when: 'built by the team', 'made after "
     "the season starts', 'everything presented weighs at most N') is COVERED. The model has no event schedule, "
     "so a rule whose time is on it (pit hours, overnight) has no place by design, not a roadblock."),
    ("'easily visible from 3 ft away', 'audible across the field', 'readable from 20 ft', 'readable from 2 m in "
     "front' (a distance or condition at which people judge a quality)",
     "a Requirement (judged): no amount of the robot is bounded; the distance is how inspectors judge and stays "
     "in its quote. A size the robot must have ('at least 4 in. high') is a Limit."),
    ("'a curved edge counts as many sides', 'a round section has an infinite number of sides', 'as judged by the "
     "head official'",
     "words that guide officials' judgment: they stay in the quote of the rule's row."),
)
