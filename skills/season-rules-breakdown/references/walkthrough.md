# Walkthrough: provisions split with the eight questions

All provisions come from an invented game, the same one `python -m game_model example` prints (crates, bins,
perches, docks, drivers, a closing window). Some are extended here to show more kinds of text. Row sketches
name types and the fields that matter; `example` and `explain` give the full form.

The eight questions: (1) who or what, (2) kind of demand, (3) what exactly, (4) when, (5) where or while,
(6) except, (7) cost, (8) what it defines on the way.

## 1. A number, with a place that changes it

> **X108** A robot may be at most 1.2 m tall, or 1.6 m with any part of its bumpers in its own dock.
> Violation: minor. If repeated, major. If the violation lets the robot reach its perch, it is not eligible
> for perch points.

| Q | Answer | Field |
|---|---|---|
| 1 | the robot | Limit.subject = robot |
| 2 | a number a program could check | Limit |
| 3 | height, as measured | measure HEIGHT, basis MEASURED |
| 4 | during play | when = the phases |
| 5 | bumpers in its own dock, or not | two Limits: InZone NOT_IN / PARTLY_IN Copy(dock, OWN) |
| 6 | none stated | allowance () |
| 7 | minor; repeated: major (same kind, instead); reaching the perch: not eligible | tier 0 minor; REPLACE tier REPEATED major; ADD tier with a Causes alternative, Cancel |
| 8 | nothing | |

Rows: `limit.x108` and `limit.x108-in-dock`, the same tiers. The "lets it reach its perch" escalation is a fact
about the violation, so it is a typed alternative (Causes of the robot's perch state), not words.
Check: `cost FILE limit.x108 --if REPEATED --holds 2` gives a major and the lost perch points.

## 2. Contact, with an exception and excuses

> **X116** A driver may not contact anything outside their station (minor), except for momentary and
> inconsequential contact, or for safety.

| Q | Answer | Field |
|---|---|---|
| 1 | a driver | Requirement.actor = driver role |
| 2 | a judged demand about contact | Requirement MUST_NOT, demands = Touches |
| 3 | contact with anything outside the station | Touches things=() excludes=(Copy(station, OWN),) |
| 4 | whole match | when = Stage.WHOLE_MATCH |
| 5 | none | conditions () |
| 6 | momentary and inconsequential; safety | allowance (MOMENTARY_AND_INCONSEQUENTIAL, SAFETY) |
| 7 | minor | tier 0 |
| 8 | nothing | |

If the rule went on "... except a driver whose feet are partly outside the station, but not on the opposing
side", that exception is about one part of the tested person: two rows, one for the driver less the feet (the
same demand), one for the feet (Touches within the opposing side). `patterns feet`.

## 3. A table with a default

> **X120** Unless the table notes otherwise, each driver board drives a single motor.
>
> | Load | Driver board | Valve block |
> |---|---|---|
> | Large motor | Yes | No |
> | Small motor | Yes (up to 3 per board) | No |
> | Pump | No | Yes |
> | Valve | No | Yes (one per port) |

Take stock first: the valve block has a pump output and valve ports (the "per port" cell says it has several
outputs). Each output is the holder the default is counted on.

| Q | Answer | Field |
|---|---|---|
| 1 | each output: the driver board (one output), the pump output, each valve port | ROBOT_PART Things; the outputs part_of the valve block |
| 2 | counts a program can check, and which kinds each may take | Limits COUNT; ONLY_THESE per device |
| 3 | how many loads on one output | COUNT per=(output,) |
| 4 | at inspection | Stage.INSPECTION |
| 5 | the default holds when the output drives any kind the table does not note | Measured COUNT per=(output,) least 1 on the un-noted kinds (same copy) |
| 6 | the noted cells | their own Limits: small motors most 3 per board; valves most 1 per port |
| 7 | none stated | consequences () |
| 8 | groups: all loads, the un-noted kinds, the small motors | GROUPINGs written here, at the table |

Check with `robot` claims that name copies: a large motor alone passes; a large and a small motor on one board
fails; three small motors pass; a pump on the pump output and four valves on four ports pass.

## 4. A group a later rule names

> **X121** Robots and their consoles may not be fastened to the field.

The robot and console rows exist from Pass 5. Write `thing.robots-and-consoles` (GROUPING, members robot and
console) here, at X121, and make it the Requirement's actor. Nothing earlier moves.

## 5. A note with a further number

> **X113** ... nor pin an opponent for more than 5 s (minor).
> *Note: a pin of more than 20 s is extreme and also earns a warning card.*

The note is official. Two Limits on the pin state's DURATION: most 5 s with the minor, and most 20 s with the
card, citing X113 for both. Both are charged when both are broken; `cost` names the other. `patterns further`.

## 6. A cost one rule puts on many rules

> **X118** The head official may give a warning card to a robot that breaks any rule again.

One CostOnRules with rules=() and one OTHER_STATED tier (the official's choice). Never a tier copied onto
every rule. Check: `cost FILE limit.x108 --holds N` with N the number `cost` prints for that tier.

> **X118** (second sentence) At match setup a robot must still meet every build rule (X110, X114, X115): the
> match is held until it does; if that is not a quick fix, the robot is disabled.

A second CostOnRules, listing the rules it names **by each row's own rule**, its first numbered rule:
`rule_rows(globals(), "X11")`. Not listed:
- the rows of the rule that states the cost, when it has limits or requirements of its own (a piece count at match
  start): they carry its tiers as their own, so listing them costs them twice, and a tier the rule gives only for
  breaking the build rules ("if a robot not meeting them plays, a card") would reach them too;
- a row of another rule that cites a build rule only for its bound ("during play the robot must stay within the
  height of X110"): it carries its own rule's cost and the any-rule cards;
- a rule of a section the words do not name: "every build rule" is the build section's rules, so an inspection
  rule (a weight checked at inspection) carries only the any-rule cards.

Write the source sentence in a reading line beside the list, and check one row of each kind with `cost`.

## 7. A box inside a rule that is out of scope

> **X130** (conduct; out of scope) Be courteous. *Box: examples of rude acts include throwing a crate at a
> person.*
> **X131** A robot or person committing a rude act listed in the box of X130 earns a warning card.

X130's Source is OUT_EVENT. Its box gets a Source of its own (key "X130 (box)", COVERED), cited with X131 by
the Requirement for X131. `todo` then shows X130 OUTSIDE and "X130 (box)" ENTERED.

## 8. A section sentence that times many rules

> **Section 9.2** The rules in this chapter hold throughout the event, not only on the field.

Every row of the rules in 9.2 has when=(Stage.ALWAYS,) and cites the section's Source too.

## 9. A value per kind of event

> **X106** 10 crates earn 1 ranking point; 8 are enough if 3 went in during Opening. At championship events
> these numbers are 12 and 10.

Ledger first: one EventKind, `event.championship` (level FIRST_CHAMPIONSHIP), and (since logs must name a kind)
`event.other` (the level left, REGIONAL_OR_DISTRICT_EVENT) for the
rest. Then one threshold: `at_least` 10 (the value given first), `instead` in the manual's order: 8 if the early
start; 12 at championships; 10 at championships if the early start (the combined case last, since the last
entry that applies wins). Check: `score` the same log at each kind of event, and with none named.

## 10. A state with two ends and a grace

> **X119** Once in Main, a driver may start a surge: it lasts 8 s, or until 3 crates enter the alliance's bin,
> whichever comes first. A crate entering the bin while its alliance surges earns 2 more points; crates
> entering up to 2 s after the surge ends still count as surged.

| Q | Answer | Field |
|---|---|---|
| 1 | the alliance (the surge); the alliance scoring | Achievements, Actor.ALLIANCE |
| 2 | a state with numbers in its definition; an action worth points while it holds | Dimensions; an Achievement with `conditions` |
| 3 | 8 s; 3 crates within each surge; 2 s after | DURATION of the surge; OCCURRENCES of the surged crate, reference Copy(surge, OWN); GRACE of the surge |
| 4 | Main; once | Award during Main; Limit OCCURRENCES most 1, when Main |
| 5 | while its alliance surges | Observed.conditions InState(ACTOR, surge, holds=True) |
| 7 | 2 more points | an Award of 2 points on the surged-crate event |

Check: a log with the surge and 3 surged crates scores 6 more; the same log without the surge is refused.

## 11. A credit of a third kind

> **X107** ... If both alliances put at least 5 crates in their bins, every team earns 1 assist credit.

A threshold with whose=EACH_ALLIANCE and an Award of OtherCredit(1). Never RankingPoints: `score` keeps the
credit apart, for each team.

## 12. Items stored, then spent

> **X119** ... Starting a surge needs 2 crates stored in the alliance's vault and uses them; the vault stores at
> most 2 at a time, and crates put in it during a surge are not stored.

| Q | Answer | Field |
|---|---|---|
| 1 | the alliance | Store holder ALLIANCE |
| 2 | a count that goes up and down | a Store, written after what fills and uses it |
| 3 | one per crate put in, at most 2; a surge takes 2 | `fills`, `most` Count(2), `used_by` Use(surge, 2) |
| 5 | not while surging | the filling event is its own Achievement, InState(ACTOR, surge, holds=False) |

Check: a log with 2 vault crates and 1 surge scores; 3 vault crates and 2 surges is refused.

## 13. A state defined by where the robot is and what it touches

> **X135** A robot is parked if its bumpers are entirely inside its dock and it touches nothing but its perch
> and crates. Parked: 3 points at the end.

| Q | Answer | Field |
|---|---|---|
| 1 | each robot | Achievement, Actor.ROBOT |
| 3, 5 | bumpers entirely in its own dock; touches nothing but its perch and crates | Observed.conditions: InZone(ACTOR, bumpers, ENTIRELY_IN, Copy(dock, OWN)); Touches(ACTOR, robot, things=(), excludes=(Copy(perch, OWN), Copy(crate, ANY)), touching=False) |
| 7 | 3 points | an Award CheckedAt the end |

`involves` stays empty: the dock and perch are named in the conditions, and are never listed twice.

## 14. Lettered acts and a field element

> **X136** A robot may not: A. climb the rail, B. hang from the rail, C. damage any field element. Violation:
> major.

Each letter is its own act: three rows (`req.x136-a`, `-b`, `-c`), since one row's demands hold together. C is
a Causes on an element state: Achievement Actor.ELEMENT "field element damaged", involves the field (bare,
SHARED), demand Causes(change=that state). A and B are robot states (climbing, hanging) with
Touches(ACTOR, robot, (rail,)) in their conditions, each a MUST_NOT InState demand.

## 15. An allow-list member allowed in one act

> **X137** Only drivers may steer a robot. A loader pressing the pause key is the exception.

ONLY_THESE, involves Copy(driver, OWN) and Copy(loader pressing the pause key, OWN): a PERSON state whose
condition is Touches(ACTOR, loader, (Copy(pause key, OWN),)). Never `excludes` (that takes items off the list).

## 16. An exemption that holds copy by copy

> **X114** (part) A wire on a circuit whose breaker is rated over 20 A must be 12 AWG or larger; wires a
> motor's maker fitted need not, while their breaker is the lowest the motor runs on.

(6) except: not a kind of wire (a maker's wire on an over-sized breaker is still measured) and not a place: a
quality each wire copy has or lacks. A part state (Actor.PART) "maker's wire, on the lowest breaker it runs
on", involves the wire and the breaker (bare), in the Limit's `excludes` (bare: the tested one's own). The
`example` has it as `ach.maker-wire-smallest-breaker`. A claim lists it in its excludes; the wires it leaves
out are simply not claimed. Close cousins: "port B, only with its selector off" (the part state on the
allow-list), "a relay feeding the pump may have its fuse swapped" (the part state in the no-change rule's
`excludes`), "a circuit whose breaker is the lowest that works" (a Measured COUNT of the part state per
circuit).

## 17. At any point, and a threshold over periods that depend on a state

> **X138** A robot that has left its start zone at any point in Opening earns 2 points.
> **X139** In Main the bin is open in rounds 2 and 4 for the alliance that led Opening (the field picks on a
> tie), and in rounds 1 and 3 for the other. A crate in an open bin earns 1 point; 40 such crates earn 1 ranking
> point.

X138: the state "out of its start zone" (InZone NOT_IN in its conditions), its Award `CheckedAt(at=20,
any_moment=True)`. X139: the alliance state "led Opening", `one_alliance=True`, judged by the field system; the
crate event twice, conditions "led Opening" held and not held; an Award per open round of each case (none for a
closed bin); ONE threshold whose `counts` are all those Awards, at_least 40. Never two thresholds, one per case:
the number would be written twice.

## 18. A cost at the official's choice, and a cost per contact

> **X140** Drivers may not climb the perch (spoken warning; a card if again). Climbing the opposing perch: the
> head official may give a card.
> **X141** A robot fully beyond the line in Opening: major; one more major for each contact with an opponent
> while beyond it.

X140: tier 0 the warning; a REPLACE tier, the card, trigger LATER_OFFENSE; a REPLACE tier, the card, applies_if
Touches(ACTOR, driver, (Copy(perch, OPPONENT),)), `officials_choose=True`. `cost --holds 2` gives it. X141: two
rows: the crossing (MUST_NOT InZone ENTIRELY_IN, major), and the contact while beyond (MUST_NOT Touches an
opponent, the crossing's place as its condition, major ONCE): crossing and two contacts cost three majors.

## 19. States built from other states, and an act only in a window

> **X142** Before the match each alliance sets its perch high or low. A robot on its perch at 122 s while that
> perch is set high earns 4 more points. A crate is stacked if it rests on another crate and is not still in
> its starting place; a robot may not touch an opponent's stacked crate. A robot controlling 2 or more crates
> at once may do so at most 3 times per match (minor).
> **X143** A driver may press the alliance's call button in the first 30 s of Main. If both alliances press it
> in that time, every team earns 1 more assist credit.

Question 5 asked of each state being defined: what it touches, which of its own states, how many it has, when.
"Set high": an element state of the perch (Actor.ELEMENT, the perch bare). "On a perch set high": a robot state
whose condition Touches `Copy(perch set high, OWN)`: the perch it is on is in that state, so one state and one
Award (4) per value, whatever the copy; never one per perch with the same 4 (that writes it twice). "Stacked":
a piece state whose conditions are Touches another crate and InState "still in its starting place", holds
False: the same crate's other state. "Controlling 2 or more": a robot state with a Measured COUNT of the piece
state "the robot controls" per EACH_ROBOT, least 2; "at most 3 times" is a Limit OCCURRENCES on it. X143: a
WINDOW 20-50 s, the press an alliance EVENT with `when` that window, and a CountAtLeast of the press, at least
1, whose EACH_ALLIANCE, its Award OtherCredit 1. `score` refuses a press listed under Main as a whole. The
`example` holds all of these (`ach.on-high-perch`, `ach.crate-stacked`, `ach.loaded`, `ach.both-called`).

## 20. Statements first, then rows (X108, X144)

> **X144** A team's second warning card in a match, from any rules, is given as a disqualifying card; in playoff
> matches cards count for the whole alliance. Each bin has three shelves: 4 crates on each shelf earn 1 ranking
> point (2 such shelves are enough after an early start).

The eight answers go into statements (`statements.md`; the full lines are in `example_statements.jsonl`):

| id | modality | subject | number | conditions / exceptions | rows |
|---|---|---|---|---|---|
| st.x108-3 | MUST | thing.robot | HEIGHT most 1.2 m ALLOWED | ELSEWHERE "or 1.6 m with ... in its own dock" | limit.height |
| st.x108-4 | MUST | thing.robot | HEIGHT most 1.6 m ALLOWED | PLACE "any part of its bumpers in its own dock" | limit.height-in-dock, thing.bumpers |
| st.x144-1 | IS | pen.card | COUNT least 2 items | | addsup.team-cards, pen.dq-card |
| st.x144-2 | IS | pen.card | COUNT least 2 items | MATCH_LEVEL "in playoff matches" | addsup.alliance-cards |
| st.x144-4 | EARNS | ach.stocked-bin | 1 ranking points | AMOUNT "4 crates on each shelf" | the shelf states, ach.shelf-full, ach.stocked-bin, award.stocked-bin |
| st.x144-5 | IS | ach.stocked-bin | COUNT least 2 items | STATE "after an early start" | ach.stocked-bin |

The split follows the rules: "at most 1.2 m, or 1.6 m with ..." is two MUST (different conditions); the two
card sentences are two IS (different match levels, so two AddsUp rows); "4 on each shelf" is one EARNS whose
AMOUNT is one number on each of three counts, so one CountAtLeast with `each` (4 written once) and the bonus
counting it (3, or 2 after an early start: an `instead`). A statement no row can hold keeps its finding:
`st.x105-3` (points that grow with a measured amount) is PLACEMENT and names the Gap. Then `check_statements.py`
lists every rule still without statements, and every row of a rule that no statement names (UNTRACED).

## 21. One definition, read from either side; "that robot"; numbers by kind

> **X150** (not in `example`) Balls are shared: any alliance may score any ball. A ball is scored in a bin
> if it is inside the bin and not touching a robot of that alliance. A robot may not touch a ball scored in an
> opponent's bin (major); one more major for each such ball it de-scores.
> **X151** A robot may not carry a ball dropped by the feeder until it touches anything besides that robot.
> **X152** Only ports A/B 2100-2110, A 2200 and A/B 7000-7010 may be used.

X150's definition is written once, from the bin owner's side: a piece state of the ball with InZone ENTIRELY_IN
`Copy(inside the bin, OWN)` and Touches `Copy(robot, OWN)`, touching False. The alliance scoring it names it
bare. The rule reads it from the other side: Touches things `Copy(scored, OPPONENT)`, its statement's object
`ach.ball-scored:OPPONENT`. Never a second, mirrored state (the definition twice), and never the bare state
with `within` the opponent's bin (it reads "scored in its own bin" inside the opponent's: nothing; `check`
reports empty-within). "De-scores": a piece state "not scored" (InState of the scored state, holds False),
brought about: `Causes(change=Copy(not scored, OPPONENT), within=(Copy(bin, OPPONENT),))`, a row of its own
with a PER_ITEM major. X151: in the piece state the robot bare is that robot itself, so "touches anything
besides that robot" is Touches(part=ball, things=(), excludes=(robot,), touching=False); `Copy(robot, OWN)`
would free a ball that touched a partner. "Dropped by the feeder ... until" is its history: the officials'.
X152: port A and port B are ROBOT_PART Things, a GROUPING lists them, and ONE Limit ID_NUMBER on the group
holds 2100-2110 as its own bounds, `Bound(2200, only=(port A,))` and `Bound(7000-7010)`. Each number once; a
claim names port A or port B, and each claimed port may meet any one row.

## 22. Lists of a kind, a state that names itself, a place at the start

> **X153** (not in `example`) Only motor kinds M1 and M2 may be used. Only controller kinds C1, and C2 for
> controlling its own built-in motor only, may be used.
> **X154** A robot is on a bar if it touches its alliance's high bar or low bar and touches only those bars,
> crates, and another robot that is itself on a bar. On the high bar: 6 points; on the low bar: 3.
> **X155** Each alliance has a side station and a main station. A driver may not contact anything outside the
> station in which they started the match.

X153, question 1 (who obeys): the robot. Question 2 (which demand): two allow-lists, and "of which kind?" is
part of the demand: a ROBOT_PART Thing "motor" and one "controller" (copies Blank.NOT_APPLICABLE, part_of the
robot), each in its Requirement's `among`; M1, M2, C1 and C2 are their items (never part_of the kind). C2 "only
for its own built-in motor" is a part state of C2 on the list. Statements: `st.x153-1` ONLY_THESE, subject
`thing.robot`, object `thing.motor-m1:OWN`, `thing.motor-m2:OWN`, `among` `["thing.motor"]`; `st.x153-2` the same
for controllers. `applies` on C1 lists the controller rule only; a motor M3 no row names is still forbidden.
X154: one union state "on a bar" (Touches either bar of its alliance; an only-contacting list of both bars, crates
and `ThisState(side=ANY)`: "another robot", no side named), then the cases "on the high bar" and "on the low bar",
each InState of the union plus its own bar, each with its Award. Two robots hanging and touching each other
both qualify; a robot touching a partner on the floor does not. The list is written once, in the union.
X155: the stations are Zones of each alliance; "started the match in the side station" is a person state with
InZone ENTIRELY_IN `Copy(side station, OWN)` and `decided_at=Instant(0)`, and the same for the main station; one
Requirement per station: condition InState of its state, demand Touches things=() excludes the station. The
state holds after the driver leaves, so the rule binds exactly when it is broken.

## 23. A state used after its own time; a count that pauses and ends for good

> **X105** (part) ... touching only its perch, crates, other robots that are themselves on their perch, and a
> partner pushed in violation of X109 ... (the perch is checked at 122 s; X109 binds in the closing window, 100
> to 120 s).
> **X156** (not in `example`) A robot may not pin an opponent for more than 5 s. The count pauses while the two
> robots are more than 2 m apart and resumes if they come back within 3 s; it ends for good once the pinning
> robot is itself pinned.

X105, the excepted partner. Question 5 for the state being defined: where (touching its perch), touching what
(an opponent, directly or through a crate: what X109 forbids, from the pushed robot's side), and its time. Ask
when the rows that name it are checked: the perch at 122 s, after X109's window. So the statement is IS with a
TIME condition and `holds` EVER_IN, and the state has `ever_in=(the closing window,)`: from its first moment
there it holds to the end. `when` would say "only in the window", so at 122 s no partner could be in it and the
exception would never apply (`check` reports dead-at-check); no time at all would test the push at 122 s; no
conditions would leave X109 in words. The perch state lists `Copy(pushed, OWN)` in its only-contacting list. Case:
a partner pushed at 110 s that leans on the perched robot at 122 s is excused; a partner pushed at 60 s is not.
This is `example`'s `ach.pushed-on-perch`, and its ledger's `st.x105-2`.

X156. One state, the pin (involves `Copy(robot, OPPONENT)`), which the DURATION Limit (most 5 s) counts. "Apart"
is a state (its DISTANCE 2 m a Dimension of it, reference Tested.OTHER_ROBOT: the robot the pin is with). The
pause has a stated resumption and end ("resumes if they come back within 3 s"), so it is a Pause: on_any
InState(ACTOR, apart, True), resumed_by () (back within 2 m, by either robot: mover Blank.NOT_APPLICABLE),
ends_after 3 s; statements PAUSES and RESUMES. Case with a third robot: the pinner backs 3 m from the pinned
robot while another opponent stands 1 m away: paused (reference `Copy(robot, OPPONENT)` would measure to the
nearest opponent and keep counting; `check` pair-reference). "Ends for good once the pinning robot is itself
pinned" is `ended_by`: InState(ACTOR, ThisState(OPPONENT), True), others in the pin acting on this robot; the
statement has an ENDS condition. Cases, through `timeline`: pinning 2.5 s, apart 1.5 s, pinning 1 s more: one
count of 3.5 s; apart 4 s, then pinning: a new count; pinning 2.5 s, itself pinned 1 s, pinning again: a new
count from 0, though the gap is under 3 s. A partner of the pinned robot that pins another robot
ends nothing: being pinned is the pin acting on it, not contact with a robot that pins. Elsewhere "a pinned
opponent" is InState of `Copy(pin, OPPONENT)` on the other robot (`example`'s ram rule). Verified on these rows
in `_scratch` of the round that wrote this section.

## 24. A whole less one part; a robot touched where it is

> **X105** (part) ... touching only its perch (the perch's posts only via its bumpers), crates, ...
> **X157** A robot may not touch an opponent robot whose bumpers are in this robot's dock.

X105's statement `st.x105-4` (in the example's ledger): IS, subject `ach.on-perch`, a CONTACT condition "no part
of the robot but its bumpers touches the perch's posts". Rows: `thing.perch-posts` (part_of the perch, so the
only-contacting list's own perch already allows the bumpers there) and `thing.robot-less-bumpers` (part_of the
robot, `leaves_out=(bumpers,)`), and in the state a second Touches(ACTOR, that Thing, (Copy(posts, OWN),),
touching=False). Case question: the frame resting on a post: the frame is a part of the robot not left out, so
the condition fails, not on the perch (as the rule says); only the bumpers on a post: on the perch. The two
forms earlier readers tried both pass `check` and are wrong: a Thing labelled "excluding bumpers" with no
`leaves_out` (the statement check lists it under LABEL_NARROWS; `applies` binds no other part to it), and "the
parts outside the frame" by a Dimension alone (the bumpers are outside the frame too, so the bumpers were
forbidden). With `leaves_out` the place form is right as well.

X157. "Whose bumpers are in this robot's dock" is a condition on the robot touched. Write that robot's state
from its own side, "bumpers in the opposing dock" (InZone(ACTOR, bumpers, PARTLY_IN, Copy(dock, OPPONENT))),
and the rule's demand Touches(ACTOR, robot, (Copy(that state, OPPONENT),)): touching an opponent in that state.
Not `involves` plus Tested.OTHER_ROBOT: the contact already names the robot, and OTHER_ROBOT is the robot a
state between two robots acts on (section 26), not a robot a rule touches (both forms are refused, and the
messages point here).

## 25. A reading log line

```python
# READING: X120 "per port" read as the valve block having separate outputs; default counted per output.
# READING: X131 "rude act" taken from the box of X130 only; other conduct stays out of scope.
# READING: X130 out of scope: conduct at the event (OUT_EVENT).
# READING: X132 "only work on the robot while pits are open" governs what teams do at an event: OUT_EVENT.
```

## 26. A pin's own contact; a table through `table`; one bound in two rules

> **X113** (part) A robot pins an opponent while it keeps that robot from moving by contact, directly or
> through a crate. ...

Statement: IS, subject `ach.pin`, a CONTACT condition "by contact, directly or through a crate". The pin is a
state between two robots (its involves names Copy(robot, OPPONENT)), so "that robot" is Tested.OTHER_ROBOT
everywhere inside it: its contact is Touches(ACTOR, robot, things=(Tested.OTHER_ROBOT,), via=(Copy(crate,
ANY),)), in `begun_by` (section 27), beside "2 m apart from each other" (reference OTHER_ROBOT) and "either has
moved" (InState on both).
Case question: a robot holding an opponent against a wall touches that opponent itself: the contact holds. A
robot near an opponent it never touches is not pinning it, whoever else is near. Never Copy(robot, OPPONENT) in
the Touches: that is any opponent, and the pin's involves already holds it (refused, with this form named).

> **X158** (invented) Each wire must be at least the size Table 9-9 gives for its breaker.
>
> Table 9-9: | 21-30 A breaker | 14 AWG | / | 11-20 A breaker (rowspan 2: 18 AWG) | / | pump circuit |

```python
T99 = find_table(MD, "Table 9-9")          # from game_model.manualtext import find_table, read_manual
for n, row in enumerate(T99["rows"][1:], 1):
    head, size = row["values"]            # the merged 18 AWG filled into the pump row
    ST.append(st(f"st.table-9-9-{n}", "Table 9-9", row["quote"], "MUST", "thing.wire", "be sized", ...,
                 rows=[f"limit.table-9-9-{n}"]))   # quote: that row's own words; the merged cell only in row 1
    ROWS.append(...)                      # the Limit for that band, made in the same pass
```

One loop pass makes each statement and its rows together, so they cannot drift and UNTRACED stays empty; the
row's `page` is where it begins, and a cell holding several entries gives them apart in `entries`.

> **X108** (part) A robot may be at most 1.2 m tall ... **X159** (invented) In its starting place a robot may be
> at most 1.2 m tall (minor).

X159 restates X108's bound, narrower in time, at the same cost: one Limit (X108's) citing both rules, and
X159's statement naming it. A second Limit would never decide a case (`check` limit-shadowed). With a
different cost or number, two Limits.

## 27. A count begun by one thing and run on others; points per robot past the first; copies around the whole

> **X113** (part) A robot pins an opponent while it keeps that robot from moving by contact ... A robot may not
> pin an opponent for more than 5 s (minor) ... The pin count pauses once the two robots are 2 m apart from each
> other, until the pinning robot moves back within 2 m; the pin ends if that pause lasts more than 4 s. The count
> also pauses while either has moved 2 m from where the pin began. A pin ends for good once the pinning robot is
> itself pinned.

Statements (the example's ledger): IS `ach.pin` with a STARTS condition "keeps that robot from moving by
contact" (`st.x113-1`); IS `ach.pin-apart` and `ach.pin-moved` with their numbers; IS `ach.pin` with PAUSES
"2 m apart" and RESUMES "the pinning robot moves back within 2 m" (`st.x113-7`) and TIME_BETWEEN most 4 s
(`st.x113-8`); IS with ENDS (`st.x113-4`); MUST DURATION most 5 s. Between the pauses the count runs whether the
robots touch or not: what starts it (the contact) is not what keeps it running. Rows: `begun_by` the contact;
"moved" is a plain pause (no resumption stated: `conditions` hold it False on ACTOR and OTHER_ROBOT); "apart"
has its own resumption, mover and end: a Pause(on_any=(InState(ACTOR, apart, True),), resumed_by=(),
mover=Tested.ACTOR, ends_after=Duration(4)); `ended_by` "itself pinned". The answers, worked before any row:

| Time | What happens | Count |
|---|---|---|
| 0-1 s | A pins B | runs: 1 s |
| 1-3 s | A backs off 1 m, no contact | runs (no pause named): 3 s |
| 3-4 s | A drives 3 m away | paused (apart): 3 s |
| 4 s | B, the pinned robot, drives back within 2 m | still paused: only the PINNING robot's return resumes |
| 6 s | A drives back within 2 m | resumes: over 5 s at 8 s, minor |
| (other case) 3-8 s apart, A never back | the pause outlasts 4 s at 7 s: the pin ends; a pin at 8 s is a new count |

Then the same cases through the rows: `timeline FILE ach.pin` lists the facts (`begun_by.1` the contact,
`conditions.1-2` neither moved, `pauses.1.on_any.1` apart, `ended_by.1` itself pinned), and a case file
`{"end": 9, "steps": [{"at": 0, "holds": ["begun_by.1", "conditions.1", "conditions.2"], "moved": ["ACTOR"]},
{"at": 1, "holds": ["conditions.1", "conditions.2"], "moved": ["ACTOR"]}, {"at": 3, "holds":
["pauses.1.on_any.1", "conditions.1", "conditions.2"], "moved": ["ACTOR"]}, {"at": 4, "holds": ["conditions.1",
"conditions.2"], "moved": ["OTHER_ROBOT"]}, {"at": 6, "holds": ["conditions.1", "conditions.2"], "moved":
["ACTOR"]}]}` run with `timeline FILE ach.pin CASE.json` gives one occurrence of 6 s and limit.pin-time broken
at t=8. With the apart pause as a plain condition, B's return at 4 s resumes the count (broken at 6 s, a foul
the rule does not give); with the contact in `conditions`, 1-3 s would not count: forms that pass `check` and
decide a case wrongly. A rule whose box says a re-pin within the time continues the count ("if it re-pins the
same robot before the 3 s, the count resumes") has the contact in the Pause's resumed_by (`patterns re-pin`).

> **X145** Each alliance's rack has 7 slots in a row. Three neighbouring slots each holding a crate make a chain,
> worth 4 points ...; a crate counts in one chain only, and chains are counted to give the most.

Statements: IS the slots (COUNT 7); EARNS 4 points per chain with an AMOUNT condition "three neighbouring slots
each holding a crate" and `groups` RUNS (`st.x145-2`). Rows: an element state "slot holding a crate" (the slot
bare and the crates in involves; an element has no contact of its own), the alliance state "chain" with ONE
Measured COUNT of it per (EACH_ALLIANCE, the rack), least 3, groups=Groups.RUNS, and one Award of 4. Cases: slots
1-7 filled make 2 chains (8 points), 1-3 and 5-7 make 2, 1, 2, 4, 5 none; a log lists `"copies": [1, 2, 3, 5, 6,
7]` with `"count": 2`, and `score` refuses a count the copies do not make. A COUNT per rack with no groups would
hold once per rack (1, 2, 4, 5 would earn a chain); a case per position would overlap and write 4 points seven
times; a Store would spend crates for good.

> **X160** (invented) Each alliance earns 2 points for every robot on its perch past the first.

Statements: IS the alliance state "more than 1 robot on its perch" (AMOUNT condition "robots on its perch",
COUNT least 2) and EARNS 2 match points with an AMOUNT condition "past the first". Rows: the state, a Measured
COUNT of `ach.on-perch` per EACH_ALLIANCE least 2; ONE Award of Points(2) with each_beyond=Count(1). Case
question: three robots earn 4 points, two earn 2; the log says `"counted": 3`. A second state for "a third
robot" would write the 2 twice, and occurrences "beyond the first" in words would let a log list either 1 or 2.

> **X161** (invented) Each robot shows its number in at least 3 places about a quarter turn apart.

Statements: MUST COUNT least 3; MUST ANGULAR_SPACING least 90 deg ("about": judged_by INSPECTORS). Rows: two
Limits on the number (a ROBOT_PART, never a MARKING), per EACH_ROBOT. Case question: numbers on 3 sides of a
box (90, 90, 180 apart) pass; three side by side on the front fail; so no `most`.

If one statement of a rule had no place, the others would still be rows in the season, and that one statement
alone would carry the finding.

## 28. Weight borne, not contact; a pause timed by its cause; an award a violation gives

> **X142** A crate is stacked if it rests on another crate and is not still in its starting place.

Statements: IS `ach.crate-stacked` with a SUPPORT condition "rests on another crate" and a STATE condition "is
not still in its starting place" (`st.x142-3` in the example ledger). Rows: Touches(part=crate,
things=(Copy(crate, ANY),), support=Support.SOME) and InState of the starting-place state, False. Case question:
a crate leaning against another but standing on the floor is not stacked; one on top of another is, even while
a robot also touches it. Written as plain contact, the first would count. "Fully supported by the robot" is
support ALL; "not supported, directly or through crates, by a robot of its alliance" is touching False, SOME,
via the crates.

> **X171** (invented) The pin count pauses once the robots are 2 m apart, until the pinning robot moves back;
> the pin ends once they have been apart for more than 3 s.

Statements: IS the pin with PAUSES "once 2 m apart", RESUMES "until the pinning robot moves back", ENDS "apart
for more than 3 s". Rows: one Pause, on_any InState apart, mover ACTOR, ends_after_held 3 s (the words time the
separation), ends_after Unbounded. Case (`timeline`): apart from 3 to 5 s, the pinned robot drives back at 5,
the pinner returns at 9: apart only 2 s, so the count resumes at 9. With ends_after 3 s the pin would end at 6.
X113's "the pin ends if that pause lasts more than 4 s" times the pause itself: ends_after 4 s, as the example has it.

> **X109** The contacted robot ... is awarded the perch points, regardless of eligibility.

Rows: the Deem in the rule's ADD tier. A match you score by hand where it happened lists the award's line as
any other, with `"deemed_by": "req.perch-protection"`: `score` pays it and asks for none of the states the
perch needs; a line naming a rule that deems nothing is refused.

## 29. "Or" between cases of different kinds; "and" in a cost; a grace after one end; who holds whom up

> **X172** (invented) A crate is placed on the low shelf if it is not touching a robot of that alliance, and
> A. touching the shelf, or B. resting on a crate that touches the shelf. Each placed crate earns 2 points.

Statements: IS `ach.crate-on-low-shelf` with a CONTACT condition "not touching a robot of that alliance" (no
case), a CONTACT condition "touching the shelf" with `"case": "A"` and a SUPPORT condition "resting on a crate
that touches the shelf" with `"case": "B"`; EARNS 2. Rows: the piece state "touching the shelf" first; then ONE
state whose conditions are the robot Touches (touching False) and AnyOf(cases=(Touches the shelf, Touches the
first state with support SOME)); one Award. Case question: a crate leaning on the shelf's face from the floor
(A only) is placed; a crate lying across one that touches the shelf, not touching the shelf itself (B only), is
placed; a crate only brushing one that touches the shelf is not. One Touches with contact would place the third;
one with support would refuse the first; a state per case writes 2 twice and counts the shelf twice toward a
"7 on each shelf" bonus. A rule naming "placed crates" names this one state.

> **X173** (invented) Minor. If strategic, major. If strategic and again later in the event, major and a card.

Statements: one per sentence; the third has two STATE conditions, "strategic" and "again later". Rows: tier 1
REPLACE applies_if (GAINS_ADVANTAGE,); tier 2 REPLACE applies_if (AllOf(parts=(GAINS_ADVANTAGE,
LATER_OFFENSE)),). `cost --if GAINS_ADVANTAGE LATER_OFFENSE` gives major and card; `--if LATER_OFFENSE` alone
the minor; `--if GAINS_ADVANTAGE` the major. Words (OTHER_STATED) would give the major with no card from the
same typed facts.

> **X174** (invented) A surge lasts 8 s or until 3 crates; there is a 2 s extension on the end of the 8 s.

Rows: as X119, but the GRACE Dimension's reference is the DURATION Dimension: after the third crate the surge
simply stops. Case question: the surge ends at 5 s by its third crate, a crate lands at 6 s: not surged.

> **X175** (invented) A robot may not suspend from field elements other than the bars, nor fully support a partner.

Rows: one Requirement per act (lettered acts each forbidden): Touches(things=(the field group,), excludes=(the
bars,), support=HANGING); Touches(robot=OTHER_ROBOT, part=robot, things=(ACTOR,), support=ALL) with involves
Copy(robot, OWN). Case question: a robot standing on the carpet breaks neither; with SOME it would break the
first at every moment.

## 30. A judged act through contact; holders a later table counts on

> **X176** (invented) A robot may not grab, hook onto or become entangled with field elements other than the bars,
> nor strike the station wall. Violation: minor; if repeated, major.

Statements: one per act (A. grab, B. hook onto, C. become entangled with, D. strike), each MUST_NOT with `demand`
JUDGED, a CONTACT condition "field elements" and a LEFT_OUT exception "the bars". Rows: one Requirement per act,
demands=(), conditions=(Touches(things=(the field group,), excludes=(the bars,)),), labelled by the act, each with
the two tiers. Case question: a robot driving on the carpet, or brushing a rail on its way past, breaks none of
them; a robot whose arm closes on a rail breaks A, as the officials judge. Typed as the demand, the contact would
break every one at every moment (the statement check's ROW_DIFFERS: "demands CONTACT the words do not").

> **X177** (invented) Each controller drives 1 motor. Table X-3, printed two sections later: each breaker feeds
> at most 1 controller or 3 lamps.

Rows: in Pass 5, before any item table: the circuit, the breaker (part_of the circuit) and the controller kind
(part_of the circuit). The motor kinds are part_of the controller; the lamp part_of the circuit. Then Limit COUNT
of the controller per (circuit,) most 1, and of the lamp per (circuit,) most 3. A motor kind part_of only the
robot is never on a controller: `check` notes empty-holder.
