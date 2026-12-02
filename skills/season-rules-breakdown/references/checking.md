# Checking the work

`check` says rows are well formed and consistent with each other. It cannot say they mean what the manual
means. These checks do. Work out every expected answer from the manual by hand first, write it down, then
ask the tool.

## As you go (every few rules)

- `python -m game_model check FILE`: fix every problem before writing more. The messages name the field and
  the fix; read them, do not guess.
- `python -m game_model show FILE ID` on the row you just wrote: read it back as a sentence ("a robot, at
  inspection, measured, at most ...") and compare it with the quote.
- `python -m game_model todo FILE --manual manual/manual.md`: the rules you finished should read ENTERED. NAMED_ONLY
  means only naming rows cite it; its demand, bound or cost is not written yet.

## Behaviour scenarios (Pass 9)

Write each scenario as: rule key, situation, expected answer from the manual, command, answer given.

| Kind of rule | Scenario | Command |
|---|---|---|
| A Limit with a number | a value inside, a value outside, the exact edge | `robot FILE CLAIMS.json` |
| Points per counted item | a count at the threshold and one above it (2 and 3 robots) | `score` with `"counted"` |
| A timed state | each answer worked from the manual first, then one case each: begin; a gap with no contact; a pause and who resumes it (the pinner back, then the PINNED robot back); a re-pin inside and outside the stated time; one criterion's pause then another's; an end for good | `timeline FILE STATE CASE.json`; `cost --seconds` with the time over |
| A count in groups (Measured.groups) | copies that make no group ("1, 2, 4, 5"), one ("1-5"), several ("1-7"); a log claiming more (refused) | `score` with `"copies"` (RUNS) or `"counted"` (SETS) |
| Two allow-lists of Routes for one actor | each list's own kind of piece by its own route (allowed), and by the other's (forbidden); `check` shows no allow-list-kind | `check`; `applies` on each piece |
| A store | a log that uses what it filled, and one that uses more (refused) | `score` |
| A threshold "may increase" at some events | the log at that kind of event: match points given, ranking points not told | `score` |
| A Limit with a condition | a design where the condition does not hold (DOES_NOT_APPLY) | `robot` |
| A Limit tied to one copy (`per` names a holder) | two copies, one bad and one good; claims name each copy | `robot` with `"copy"` |
| A rule with tiers | the plain cost; each escalation; each added effect | `cost FILE ID --if WORD --holds N --at PERIOD` |
| A count with a per-item cost | 3 items over a limit of 1 | `cost FILE ID --items 3` |
| A further threshold | a value over both | `cost` on each; each names the other |
| Scoring | a hand-worked match with every action, a threshold, a cap | `score FILE LOG.json` |
| A value per kind of event | the same log at two kinds of event (`"events"` in the log), and with none named (no number) | `score` |
| Points that need a state | the log with the state, and without it (refused) | `score` |
| A rule at some events only | the robot at a kind where it holds, and where it does not | `robot --event ID` |
| A tolerance | a value inside the tolerance but beyond the stated bound (PASS), and beyond both (FAIL) | `robot` |
| An exemption by a part state | a claim that leaves the state out (as the Limit does) over and under the bound; one that does not (CANNOT_TELL) | `robot` |
| A state only one alliance holds | a log where both alliances hold it (refused) | `score` |
| A threshold over awards of several cases | occurrences in a period with no award for that case are not counted | `score` |
| A cost at the official's choice | without `--holds N` (not given) and with it | `cost` |
| An act only in a window (`Observed.when`) | the log listing it in the window, and under a later period (refused) | `score` |
| A state held once reached (`ever_in`) used by a state checked later | by hand: a partner pushed early in the window, at rest when checked (it counts); `check` shows no dead-at-check | `check`; `score` with it listed under its window |
| A timed count with pauses and a final end (`ended_by`) | a pause that resumes (one count), a pause that outlasts its end (a new count after), a final end then a restart at once (a new count) | `timeline FILE STATE CASE.json` |
| A state between two robots (a pin's "apart from each other", "either robot has moved") | by hand: the pinner backs away from the pinned robot while a third robot stands close (paused); the pinned robot is pushed 2 m (paused); `check` shows no pair-reference | `explain Tested.OTHER_ROBOT`; `check` |
| A dispute the order of authority cannot settle | the log under both readings: DISPUTED with a result each (or one, when they agree) | `score`, `robot`, `cost` |
| "Both alliances each" | the log with both, and with one alliance only (not reached) | `score` |
| Points by the setting of the element touched | one robot on each setting: each value once | `score` |
| Penalties that add up (AddsUp) | two cards to one team (disqualified: 0 ranking points), one card each to two teams (not), the same in a playoff (the alliance 0 and loses) | `score`; `cost ID --earlier PEN` |
| One number on each of several counts (`each`) | every count at the number (reached), one just under (not), all in one count (not: never added) | `score` |
| Allowed numbers by kind (`Bound.only`) | two items of one kind on two different rows (PASS); a number listed only for the other kind (FAIL) | `robot` |
| Structure | a part, a zone, a piece kind: the rules you expect bear on it | `applies FILE ID` |
| A whole less a part (`leaves_out`: "only via its bumpers") | by hand: the frame resting on the posts (not in the state), only the bumpers touching (in it); `applies` on another part (bound) and on the part left out (LEAVES_OUT) | `show`, `applies FILE ID` |
| Two allow-lists of different kinds on one robot (`among`) | an item of each list: only its own list bears on it; the kind Thing itself: its list | `applies FILE ID` |
| Support ("supported by", "fully supported by", "resting on") | by hand: a robot that only brushes a crate resting in its bin (still scored), a crate leaning on the bin's outer wall but resting on the floor (not supported by the bin); read the state's Touches: `support` SOME or ALL, never a plain contact | `show FILE ID` |
| A pause ended by a time ("separated for more than 3 s"; "wait 3 s, a re-pin within 3 s resumes") | the robots apart 2 s, then the PINNED robot comes back and the pinner returns later: the separation timed (ends_after_held) keeps the count; the pause timed (ends_after) ends it | `timeline` |
| An award a violation gives (Deem) | a log listing the award with `deemed_by` for a robot not in the state (counted), and the same line with a rule that deems nothing (refused) | `score` |
| A MUST_NOT with a typed demand | by hand: one case the demand holds in that the words do not forbid (a robot driving on the carpet, touching a rail without grabbing it): if there is one, the demand is wider than the rule | `show FILE ID`; the statement check's ROW_DIFFERS on `demand` |
| A note's example | "robot A violates, robot B does not" | whichever of the above fits |

The forms: `explain Claim`, `explain MatchLog`, and the `cost` line in `guide`.

## The mistakes earlier readers made first

Each was caught late; catch it early.

| Mistake | Instead |
|---|---|
| A per-owner row named bare (its, their, opposing left out) | a Copy at every reference; `explain Copy` |
| A qualifier only in a label ("still in place", "or later") | a field: a state, a Copy, a bound, a condition |
| A label over 100 characters | the official word; the rest in the quote |
| The match end without the pause | the clock counts every pause |
| A table or fraction copied from a text dump (older rounds) | manual.md's HTML table and its printed fraction (`<sup>`/`<sub>` or `⅜`) |
| A Gap to mark "not done yet" or a hard rule | `todo` shows what is not done; a hard rule is a roadblock |
| Two trigger words for "A and B", or OTHER_STATED words for them | triggers are alternatives: one AllOf of both (`patterns and again`); `cost` with each alone must not give the tier |
| A definition met "A, or B" in ways of different kinds as one state of what they share, a state per case, or a label | one AnyOf of the cases (`patterns any of`); work one item that meets only A and one only B |
| A grace after a state that ends by time or count, written after every end when the words name one ("on the end of the nominal time") | the GRACE's reference is that end's Dimension (`patterns which end`) |
| "Suspended from" as SOME on a group holding the carpet; the obeying robot holding up a partner as "partner supported by any robot of its alliance" | HANGING; Touches(robot=OTHER_ROBOT, things=(ACTOR,)) (`patterns hold up another`) |
| A card on top written as REPLACE, or an escalation as ADD | the manual's word decides (`guide` Costs): "plus", "and", "an additional" ADD; a cost named alone REPLACEs |
| Escalations by contact or place left in words | a typed alternative (Touches, InZone, InState, Causes) |
| A build rule and a play rule merged into one row | two rows: their times and costs differ |
| A group's members moved or copied when a later rule named the group | write the group at that rule |
| An "excluded" item on an allow-list read as "not covered" | it comes off the list: not allowed |
| Intent written as a robot state | `allowance` UNINTENDED |
| A section sentence ("in this chapter ...") cited nowhere | every row of those rules cites it |
| "Unless noted, one per device" counted per device when the device has separate outputs | count per output |
| A FEATURE part_of a GROUPING (an edge shared by a group's members) | part_of the whole it is a point of, or one FEATURE per member |
| One scoring row for "active only in some rounds", the schedule only in the quote | an Achievement per case, the state in `conditions`, the rounds in Award periods, and ONE threshold counting those Awards |
| "Not boosted" or "if it led" only in a label, or the scorer's own state in `involves` | Observed.conditions (`patterns while boosted`) |
| One threshold for a value that differs by kind of event, or three told apart by label | EventKind rows and `instead` (`patterns kind of event`) |
| A third kind of credit written as ranking points | OtherCredit |
| A section's "measured with a tolerance" folded into the bounds | the stated bound, and `tolerance` |
| A state of a shared field element ("damaged") written as an alliance's or a robot's own state | an element state (Actor.ELEMENT), the element bare |
| "Fully beyond", "partly in", "only contacting" left in a state's words, or a zone in its `involves` | the state's conditions: InZone, Touches |
| Lettered acts under "may not" in one row, or folded into one combined state | one row per item |
| "Must have 2 stored, uses them" written as a state with a COUNT | a Store, with a Use per spender |
| "Momentary and not used to gain anything" squeezed into the nearest single word | an Excuse of both qualities |
| An exception made of pieces in a state written as a complement state | `excludes` the piece state |
| A box needing its own Source written as a numbered rule (so `todo` counts it) | SourceKind.NOTE |
| "Plus a card if again", "an additional major" restated in a REPLACE tier with the first cost (older packages refused the ADD) | an ADD tier with only the added cost; "and for every 3 s a major": one tier, both Sanctions, the major with Every |
| A number worked out rather than read ("6 in all") | only numbers the manual states |
| A quote with "?" for a fraction a text dump lost (older rounds) | the words as `quotes manual/manual.md` gives them |
| An out-of-scope reason kept only in a side file | a `# READING:` line at the Source |
| "One more major per contact" as a tier of the first rule (it charges the first act again) | a second row: the contact is its own violation |
| "At any point during" as an event with a ceiling of one | the state, its CheckedAt `any_moment` |
| "Provided its breaker ...", "with its switch off" left in words, or a robot-wide InState | a part state (Actor.PART): `excludes`, a COUNT per holder, or an allow-list member |
| Team equipment's acts written as robot states | a part state of the equipment, or a Requirement whose actor is the equipment |
| "At the official's choice" folded into OTHER_STATED words with a typed place | `officials_choose`, the place still typed |
| A permission-only rule written as an untrue demand ("connects only to ...") | a member of the allow-list it loosens, or an `excludes` of the rule it eases |
| A pattern followed without reading which way the rule points ("within the zone" vs "filling the zone") | read the rule the play rule points at; `patterns filling` |
| A robot claim without the Limit's `excludes` | the claim names what the Limit leaves out; CANNOT_TELL names it |
| A season variable named like a package word (`RED`, `Count`) | prefix it (`PEN_RED`) |
| An exception first left as a comment | a field; a comment holds only the reading |
| A convention that writes the same number twice (a threshold per case) | look for the field that holds it once (Awards in `counts`; `instead`) |
| The same points written once per position because each position has its own setting | an element state per setting in Touches: one state and one Award per value |
| "Not scored elsewhere" as Touches of another piece state (that is another piece) | InState of the same piece's other state, holds False, in the piece state |
| "Both alliances, within a window" as an alliance state testing the other's state, or a 0-point award | the act's `Observed.when` and a CountAtLeast with EACH_ALLIANCE |
| "Controls 2 or more" left in a state's words | a Measured COUNT in its conditions |
| A side or corner given a part state as a FEATURE | a ROBOT_PART (a FEATURE only places a size) |
| A detached part's place as a Zone in its state, or "detached from its own robot" left in words | the part state not touching the robot bare (its own robot); MUST_NOT Causes it, `within` the place |
| A structure made part of a whole it stands beside (a wall part of the field), so rules about the whole bind it | part_of only what the manual says it is part of; re-read rules that say "outside the field" |
| A number read from a figure's description instead of its image | open the figure's PNG; the description is an agent's, not the manual's |
| A bulk quote reader that misses rule keys (a space after a mark) | `todo --manual` NO_SOURCE lists every key it missed |
| Cards adding up within a match filed OUT_EVENT, or written as REPEATED or a CostOnRules with words | an AddsUp per match level (`patterns second card`) |
| "7 on each level" as a threshold per level, or a made-up level Thing | one CountAtLeast with `each`; `check` repeated-threshold |
| A word guessed from memory (a shape, a firmness) | `explain Shape`, `explain Firmness`; OTHER when none fits |
| `cost --holds N` without `--at` on a timed tier | `cost` now says "give --at"; name the time |
| No EventKind for ordinary events, so the log names none | `event.other` for the rest; the log names it |
| A count over a whole alliance where the rule counts on one copy ("from a single bar") | a COUNT per (EACH_ALLIANCE, that Thing) |
| Rules counted by hand ("49 game rules") | count the ledger against `todo --manual` |
| A statement paraphrased, or two demands in one statement | the exact words; one modality, subject and number each (`references/statements.md`) |
| A rule printed among robot rules called in scope though it governs what teams do at an event (pit hours, re-inspection, presenting the robot) | judge by what it governs (`explain Coverage`); the two readers who split on this wrote different seasons |
| "That robot" in a piece state written as Copy(robot, OWN) (every robot of its alliance), moved into the rule's demands, or done through a made-up "part of a robot" | the robot bare in the piece state's Touches (`patterns besides`) |
| A shared piece's scoring state written twice, mirrored for the opponent; or bare with an opponent's `within` (selects nothing) | one state; the rule names Copy(state, OPPONENT) (`patterns scored in an opponent`; `check` empty-within) |
| A table of allowed numbers per kind written as one Limit per kind, the shared rows copied | one Limit on a GROUPING of the kinds, `Bound.only` on single-kind rows (`patterns port`) |
| A state's narrowing only in its label, following an example | `check_statements.py` LABEL_NARROWS lists them; type the contact, log a history |
| An owner guessed for a station or role (each alliance's, when each team has its own; all three readers of one round did it, and nothing refused it) | `explain Belonging` EACH_TEAM when a rule says "to which they are assigned", "their", "of that team"; decide owners in the Pass 2 ledger |
| Two sizes of one piece told apart only by label (inner and outer diameter) | a FEATURE per face or edge, each with its Dimension |
| A thing made part of what it only stands beside (a feeder slot made part of a station that a rule treats as outside the field) | part_of only what the manual says |
| A place a rule names as "from where" put in `involves` | Causes.within or Touches.within |
| An id with spaces or a label over 100 characters, found only at load | ids `type.rulekey-short`, labels the official word; a label check before each `check` |
| A Treatment or other word built from the guide's prose | `explain Treatment`, `explain WORD.MEMBER` |
| A robot claim for a Measured condition written with the Limit's `per` | the condition's own `per` (`explain Claim`) |
| A cap read from one rule that another rule's exception raises (a 20 A fuse allowed elsewhere) | read every rule the exception names before the bound |
| Rows built in a dict of tuples (older packages did not load them) | any nesting loads now; `score` against a hand total still catches a missing row |
| A file written outside the working folder by a relative path | build every path from the working folder |
| "Only motor kinds M1 and M2" with the robot as actor and the kind only in the label, or the kind made the actor with the items part_of it | `among` = a Thing for the kind; the actor stays who obeys (`patterns only`; `check` allow-list-kind) |
| "Another robot that itself qualifies" as Copy(robot, ANY) with the qualifier in words, or the list copied into each case | ThisState in the union's only-contacting list (`patterns itself`) |
| "The area it started in" as its present place (the rule stops binding as it is broken), or as a history with no conditions | that InZone with Observed.decided_at 0 (`patterns started`) |
| "Exactly one of its perches" left to analogy | a Measured COUNT of the contact state per EACH_ROBOT, least 1 most 1 (`explain Measure.COUNT`) |
| A merged table cell written once by inventing Things, or a band's value copied onto rows that differ only in what they name | `patterns merged`: a GROUPING for rows naming things, one Limit per band |
| A table kind read as another to avoid a field (kind C read as kind A) | read each kind as printed; the Limit's own `only` |
| Channel numbers that only say which channels are which, written as Limits | a Dimension (a fact), not a bound; `check` limit-shadowed caught it |
| A part state given a Touches, refused, then left in words ("carried or worn") | part states take contact now: Touches on the part itself |
| Every rule's helper rows attached to its first statement by a script | name each row in the statement whose words name it; UNTRACED then means something |
| Rows written before their statements | statements first (Step 6); the ledger is the trace, and ROW_DIFFERS compares the two |
| The probe's statement check read as noisy (partial coverage) | `check_statements.py ... --rules KEY ...` counts only the probed rules |
| Rows of other rules (a period, a zone, a penalty kind) listed in a statement's `rows` (three readers in one round) | `rows` holds what this statement became; name the others in `object` or `when` |
| "A partner pushed in violation of rule N" with `when` = rule N's window, its user checked after the window (every check passed; the exception never applied) | `ever_in` = that window (`patterns violation`); `check` dead-at-check now reports the `when` form |
| The same state written with no time (contact tested at the later check) or with no conditions (all in words) | `ever_in`, with the conditions rule N types |
| "Ends if the pinner is itself pinned" as contact with a pinning opponent, a second mirrored "pinned" state, or an event with an OCCURRENCES Dimension (a restart within 3 s then joined the ended count) | `ended_by` = InState(ACTOR, ThisState(OPPONENT), True) (`patterns pauses`) |
| "Parts of an opponent inside its bumper opening" as a part state in Touches (refused), then a Thing part_of the zone | the robot-owned Zone in Touches.excludes, Copy(zone, OPPONENT) (`patterns opening`) |
| "Bumpers lifted out of the zone (see X)" as NOT_ENTIRELY_IN when rule X makes the bumpers fill a band smaller than they are | read rule X first: the same Limit pair, with the play rule's time and cost (`patterns lifted`) |
| A Copy on a SHARED piece in `via` | the message says so: SHARED rows are bare |
| "Apart from each other" measured from Copy(robot, OPPONENT) (the nearest opponent: a third robot nearby decides the pause wrongly); "either robot has moved" typed for the pinner only | reference Tested.OTHER_ROBOT; the moved state on ACTOR and on OTHER_ROBOT (`patterns each other`; `check` pair-reference) |
| "Until it touches anything else" typed as the present contact (a piece that bounced and was caught counts again) | that contact in Observed.ended_by (`patterns until`) |
| A qualifier in a part's or group's label ("1 A or less", "with pump", "other than the robot"), found only by re-reading | a part state, a Measured condition or members; the statement check's LABEL_NARROWS now lists Thing labels |
| "For device B only" left in a comment on a Limit for a part several devices hold | a Thing for the part in each holder (`patterns holder`) |
| "Only with its own controller" as a part state with no conditions | an allow-list each way (`patterns only`) |
| "All robots not sitting out did it" as the act plus the sitting-out state, at least 3 (a robot in both counts twice) | a state "did it and is not sitting out" plus the sitting-out state (`patterns bypassed`) |
| Times.PER_ITEM for "per additional item" | PER_ITEM_OVER_LIMIT (`explain Times`; `cost --items` shows it) |
| One Measured with edges BREAKS for a band "31-40" (a value at 40 then fell outside every band) | two conditions, one per edge (`patterns overlap`) |
| A quote that crosses a page break, shortened by hand; quotes extracted by a script of one's own; `quotes ... > file` on a console that wrote another encoding | `quotes manual/manual.md --out season/quotes.json` (UTF-8); mark a cut with `...` |
| UNTRACED cleared by a script appending rows to each rule's first statement | name each row where its words are: `rows`, or `object`/`when` for a row the statement only uses |
| The same Limit written twice, once on a Thing and once on a one-member group of it | one row citing both rules (`check` duplicate sees through the group) |
| "Only via its bumpers" as a part Thing whose label alone says "excluding", as the rule dropped, or as a split by place whose place holds the bumpers too (all three passed every check) | a Thing part_of the robot with leaves_out=(bumpers,), touching=False on what only the bumpers may touch (`patterns via bumpers`) |
| "Contacted by an opponent whose bumpers are in its zone" with the opponent in `involves` and its place on OTHER_ROBOT (refused twice) | the opponent's own state (its bumpers in its opponent's zone) in Touches.things as Copy(state, OPPONENT) (`patterns contacted by`) |
| Things another section made (a structure's parts) listed in a statement's `rows` | `object`; `rows` only what this rule's words made |
| A Dimension's `reference` to a per-robot FEATURE written bare | say whose: Copy(it, OWN) |
| A pin's own contact dropped because the opponent is in `involves` (three readers in one round) | Touches.things=(Tested.OTHER_ROBOT,) in the pin (`patterns by contact`) |
| A state declared once (sitting out before the match, the opening's result) left with no time, `decided_at` refused | `decided_at` alone, no conditions: the judge's decision at that moment |
| A note that a setup count "may fluctuate" written as a Dispute | the Supply keeps its numbers and cites the note (`patterns fluctuate`) |
| A person's or robot's own situation ("walking over it is not climbing") in `excludes` (refused) | a condition: InState of that state, holds False (`patterns exception`) |
| A rule wholly inside another's bound written as its own Limit (`check` limit-shadowed) | one Limit, the wider one, citing both rules (`patterns same bound`) |
| A table read with a reader of one's own (entries glued at `<br>`, every glossary row on one page, labels holding `<br>`) | `python -m game_model table manual/manual.md "Table N-M"`: pages, entries, filled values, exact quotes |
| A symbol typed from memory (Greek omega for the ohm sign), caught only by the quote check | copy symbols from `quotes` or `table` output |
| "A team member" as a Thing a rule on drivers then misses | a GROUPING of the roles |
| "Anything outside the field" as `excludes` of the field Thing (pieces and robots then count as outside) | a Zone for the space outside, with `within`; openings as Zones of their own |
| A pin count whose contact sits in `conditions`, so a robot that backs off 1 m and pins again starts a new, shorter count (passed every check; only a hand timeline caught it) | the contact in `begun_by`; the pauses as the manual states them (`patterns pauses`); `timeline` on each case |
| "Pauses until the PINNING robot moves back" as a plain condition held False: the pinned robot driving back resumed the count and charged fouls the manual does not give (passed every check) | a Pause with mover=Tested.ACTOR and ends_after; one Pause per criterion with its own end (`patterns pauses`) |
| "If it re-pins within 3 s the count resumes" as conditions (a robot hovering nearby was counted) or as `ended_by` (a quick re-pin started over) | a Pause whose resumed_by is the pin's contact, ends_after 3 s (`patterns re-pin`) |
| "3 adjacent slots in a row make a chain; a crate counts in one; counted to give the most" as a COUNT per row (one per row), cases per position (overlapping, 21 copies of the points) or a Store (spent for good) | a COUNT with groups=RUNS; the log lists the copies (`patterns adjacent`) |
| Two "may only ... through" route lists for two kinds of piece on one actor, each forbidding the other's (passed every check) | `among` = the kind of piece on each (`check` allow-list-kind) |
| A total over a group ("everything presented at most 150 lb") with `per` left at EACH_ITEM: each member bounded alone (only a claim caught it) | per=(Per.EACH_ROBOT,) (`patterns a total over`) |
| "Points for each additional robot" as an alliance state whose occurrences are "the number beyond the first" in words (3 robots: the log could list 1 or 2) | the state, and its Award's `each_beyond=Count(1)`; the log gives `counted` (`patterns additional`) |
| "About a quarter turn apart" as ANGLE from the part's own copies, SPACING in degrees (refused), a FEATURE angle, or only words | ANGULAR_SPACING least 90 deg on the part, beside the COUNT (`patterns quarter turn`) |
| A team number or logo on the bumpers as a MARKING (`robot` then skipped its Limits; now refused) | a ROBOT_PART part_of the cover |
| People picked out by a size ("people taller than 2 m") as a person state a worn item touches (refused) | a PERSON Thing with a HEIGHT Dimension, touched by the worn item's part state (`patterns taller`) |
| "Greater-than-momentary, more than twice" as a tier's LONGER_THAN_MOMENTARY on the third occurrence | a state held longer than momentary (Measured DURATION of the state, least Game.momentary_under) and an OCCURRENCES Limit most 2 (`patterns longer than momentarily`) |
| "Supported by" written as contact (a robot brushing a scored crate unscored it; a crate leaning on a wall scored) or as a judged state with the meaning in its label (passed every check) | Touches.support SOME or ALL; the statement's condition kind SUPPORT (`patterns supported`) |
| "Ends once separated for more than 3 s" as Pause.ends_after: the pinned robot coming back ended a count the manual keeps (passed every check) | ends_after_held, the time on_any holds; ends_after is the pause's own length ("wait 3 s; a re-pin within 3 s resumes") |
| A deemed award logged as a state the robot was not in, to make `score` pay it | the award's line with `deemed_by` (the rule) |
| Two lettered judged acts ("grabbing", "grasping") forced into one row because two rows with one label were a duplicate | one row per act, each labelled by its act |
| A zone's top written again as a HEIGHT or TOP_ABOVE Dimension | the Zone's `top` only (`check` repeated-height) |
| Statements only for numbered rules; a cited section's other items ("C.-E.", a table's maximums) never written | statements for every section of Passes 4 to 6; the statement check lists the rest as UNQUOTED |
| "Moving a piece from an opponent's complete set" re-typed as an element state because InState refused the alliance state | InState of Copy(that alliance state, OPPONENT) |
| "May not grab, grasp, attach to or become entangled with field elements" as MUST_NOT with a Touches demand on the elements, the act only in the label: it forbade driving on the carpet and touching a rail (passed every check; two of five seasons) | no demand, the contact in `conditions`, statement `demand` JUDGED (`patterns grab`); the statement check's ROW_DIFFERS catches the old form |
| "If offense is via a robot" left in a tier's `stated` words on a row for robot and console together | one row per actor; only the robot's row has that tier |
| Loads and devices counted "per breaker" or "per controller" but `part_of` only the robot: the conditions per holder saw nothing (passed every check) | holders first, each item `part_of` the holders it sits on (`check` notes empty-holder) |
| A Python name bound again ("BRANCH" for a field part, later for a circuit): the first row silently left the season | a new name; `check` notes unkept rows |
| A state "controls a piece if fully supported by or stuck in it" typed as the contact all cases share: a pushed piece counted | one AnyOf: the typed case typed, the judged case InState of a judged state (`patterns alternatives`) |
| Three Dimensions of one row for three copies' distances (every copy at all three) | a Location per copy (`patterns at different places`) |
| "Not modified except as follows" as an allow-list of change states on the motor kind that the motor table already allow-lists (`check` accepts both; each forbids the other's members) | `patterns modified`: a MUST_NOT, exempt parts in `excludes`; one kind, one allow-list |
| "Another member of its alliance" (people) as Copy(role, OWN) on a per-team role: that team only | a GROUPING of the roles belonging EACH_ALLIANCE, Copy(it, OWN) (`patterns partner`) |
| A value a pattern writes per case or per rule (points per case of the state that opens the goal; one bound in a build rule and a start rule) reported as a roadblock, or forced into one row that decided a case wrongly | the four sanctioned repeats in SKILL.md, "When something does not fit", item 3, each with a reading line |
| The field's long size as a LENGTH, a robot's height as a TOP_ABOVE the floor, a starting size only at INSPECTION, an extension measured from a projection Zone (two forms for one fact across seasons) | DEPTH, HEIGHT, Stage.MATCH_START, the perimeter Thing (`check` one-form and needed) |

## Found missing, then found

Before calling a finding PLACEMENT, ask whether the qualifier is "all of X but part Y" (`leaves_out`), a condition
on another robot you touch (its state in Touches.things), the contact of a state between two robots
(Tested.OTHER_ROBOT touched), a part's own robot (the robot bare in a part state), what starts a count as against
what keeps it running (`begun_by`), who must move to resume a pause and how long it may last (a Pause's mover,
resumed_by, ends_after), a value per counted item past a number (Award `each_beyond`), groups of neighbouring
copies (Measured.groups RUNS), copies of a part around the whole (ANGULAR_SPACING), the kind of piece a route list
is for (`among`), a fact "because of rule N" (a declared state), weight borne rather than contact
(Touches.support), what a pause's end times (ends_after or ends_after_held), an award a violation gives in a match
log (Happened.deemed_by), an alliance state of the other alliance (InState through Copy), cases of different kinds
joined by "or" (AnyOf), facts joined by "and" in a cost (AllOf), the one end a grace follows (the GRACE's
reference), weight borne from above (HANGING) or by the obeying robot (OTHER_ROBOT held up by ACTOR), a part
leaving a band it must fill only when repeated or lasting (the fill pair with one tier, `patterns leave the
band`), sides extended at once (a part per side, `patterns one direction`), robots of either alliance on one
alliance's element (two states, `patterns whoever owns`): each was reported missing before it was found.

## At the end

- `check`: no problems, and every note answered (fixed, or a reading line).
- `todo --manual`: NOT_ENTERED 0, NAMED_ONLY 0, NO_SOURCE 0; every OUTSIDE with its reason.
- The statement check (`check_statements.py ... --manual`): every kind 0 but FINDINGS, UNQUOTED 0 included; every
  finding has a layer; every LABEL_NARROWS typed or with its reading line.
- Re-read every robot, person and piece state against `patterns` once all rows exist: a state written early,
  before you met the pattern for its words, is the likeliest place for meaning left in words.
- Every scenario matches its hand answer.
- Every Gap: re-read with `patterns`; it holds only what no row can and nobody needs to calculate with.
- The reading log lists every choice between readings and every finding.
