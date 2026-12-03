# Treating each kind of text

Where each kind of text in the converted manual (`manual/manual.md`) goes, and the `patterns` words that
say more. The package (`guide`, `patterns`, `explain`) is the authority on the format; this list only
points there. A box is a `> **Box**` blockquote, a table an HTML table, a figure an image with a
description, `~~struck~~` words are deleted.

| Text | How | Ask |
|---|---|---|
| Definition (glossary, "is defined as") | a Thing, Zone, Piece or Achievement; numbers in it are Dimensions | `patterns definition`, `explain Dimension` |
| Two rules describe an exception in the same words and give it different tests | one part per definition; attach a Dimension to the part the numeric rule defines and describe judged criteria on the separately sourced part. Reuse a part when the other rule points to its definition | `patterns definition`, `explain Thing` |
| Note, box, example beside a rule | official: enter the numbers, costs and exceptions it states, citing the rule; examples become Pass 9 scenarios; advice stays in the quote | `patterns box`, `patterns note` |
| Table | manual.md's HTML table: loop over its cells in the season file (a `rowspan`/`colspan` cell holds for every row or column it spans; one table even over a page break) | `patterns table`, `patterns merged` |
| Figure | manual.md's image and its description; open the PNG for every number or label a row needs (read_from IMAGE); a point it measures from is a FEATURE | `patterns corner`, `patterns figure` |
| Cross-reference | Pass 8; cite both only for facts from both | |
| Exception in the same rule | `excludes`, `allowance`, complementary rows, a split by part, or a whole less that part (`leaves_out`) | `patterns except`, `patterns unless`, `patterns excluding` |
| "Only via its bumpers", "the robot (excluding its bumpers)", "outside its frame (except its bumpers)" | a Thing part_of the whole with `leaves_out`; Touches.part or a Limit's subject; never a label-only Thing | `patterns via bumpers`, `explain Thing.leaves_out` |
| A robot touched, with a condition on that robot ("contacted by an opponent whose bumpers are in its zone") | that robot's own state in Touches.things (Copy(state, OPPONENT)), not Tested.OTHER_ROBOT | `patterns contacted by` |
| One rule awards a thing another makes the alliance ineligible for, no order stated | the Deem's `regardless` False unless its rule says so: the Cancel applies; no reading line | `patterns ineligible` |
| Exception in another rule | that rule's row, or Waive / Exclusive / a note's own Limit | `patterns forced`, `patterns costliest` |
| Default ("unless otherwise noted", "if teams choose nothing") | the default is its own row; the noted cases are rows that hold where it does not, tied to the same holder | `patterns noted`, `patterns choose` |
| Value in parentheses | a conversion: enter the first, governing value only | `patterns parentheses` |
| Value per kind of event (a column per event level; "events held in ...") | EventKind rows; `instead` for thresholds, one row per value with `events` otherwise | `patterns kind of event` |
| Sentence on how a section's numbers are read ("nominal", "tolerance") | Dimensions' exactness; each Limit's `tolerance`, citing the section | `patterns tolerance` |
| Count over time, timed state, grace after a state (after one of its ends: the GRACE's reference) | OCCURRENCES, DURATION, GRACE (`explain Measure`) | `patterns whichever`, `patterns twice`, `patterns which end` |
| "A, or B" between conditions of different kinds; "if A and B" in a cost | one AnyOf in the conditions; one AllOf in the tier's applies_if | `patterns any of`, `patterns and again` |
| Intent ("deliberately", "in an attempt to", "or recklessly") | an excuse the rule lists, never a state | `patterns intent` |
| Excuses joined by "and" ("momentary and inconsequential") | one Excuse of those qualities | `patterns momentary` |
| Effect on a field element ("damage", "leave it open") | a Causes on an element state | `patterns damaged` |
| Items paired by position ("the robot below the lit target") | a Thing per position, an element state per pair, one robot state touching any of them | `patterns paired` |
| Items stored, then spent | a Store | `patterns spent` |
| "Supported by", "fully supported by", "resting on", "suspended from" | Touches with `support` SOME, ALL or HANGING (touching False for "not supported by"; the obeying robot holding up another: robot OTHER_ROBOT, things (ACTOR,)); never a plain contact: a robot brushing a crate does not hold it up | `patterns supported`, `patterns hold up another` |
| A count that ends "once separated for more than 3 s" against one that ends when "a re-pin within 3 s" does not come | Pause.ends_after_held (how long what started the pause holds) against Pause.ends_after (the pause's own length) | `patterns pauses`, `patterns re-pin` |
| "Is awarded X" by a violation, in a match you score | the Deem in the rule's tier; the log line of X with `deemed_by` | `explain Happened` |
| An exemption by a part's own quality ("provided ...", "with its selector off") | a part state in `excludes`, a COUNT per holder, or on the allow-list | `patterns provided` |
| "At any point during" | the state; `any_moment` on its CheckedAt | `patterns any point` |
| A rule that only permits | in the rule it loosens: allow-list member or `excludes` | `patterns permits` |
| "At the official's choice" | `officials_choose` on the tier | `patterns choice` |
| A rule another play rule points at ("see X") with a direction ("within" or "filling") | read the pointed-at rule first; the direction decides least or most | `patterns filling` |
| Two sources that disagree | a Dispute on the one field of the row (never a path), by the package's fixed order; a box gets a NOTE Source; when UNRESOLVED, the other reading typed in `overruled_value`, so every calculation reports both | `explain Treatment`, `patterns disagrees`, `patterns unresolved` |
| A glossary entry and its section listing different items; a figure's label against its rule's words | a Dispute: the later passage by revision marks (else UNRESOLVED); the rule text over the figure | `patterns glossary`, `explain Treatment` |
| A time inside a definition ("pressed in the first 30 s", used then) | a WINDOW Period and `Observed.when`; never a 0-point award | `patterns window` |
| A state that counts once it has held, named by a state checked later ("a partner pushed in violation of rule N") | its conditions and `Observed.ever_in` | `patterns violation` |
| A timed count that pauses, resumes, and ends for good one way ("ends if the pinner is itself pinned") | one state; what starts it (the pin's contact) `begun_by` when it then runs on other conditions; a plain "pauses while" a condition held False; a pause with its own resumption, mover or end a Pause (one per criterion); `ended_by`; each case through `timeline` | `patterns pauses`, `patterns re-pin`, `patterns resumed` |
| Points per counted item past a number ("for each additional robot") | the counting state; its Award's `each_beyond` | `patterns additional` |
| Occurrences made of groups ("3 adjacent slots make a chain; a crate in one chain only; counted to give the most"; "a stack per 3 crates") | the state's Measured COUNT with groups RUNS (neighbours in a line) or SETS | `patterns adjacent`, `patterns each set` |
| A state defined by a list of alternatives ("controls it if A, B, C or D") | one state, one AnyOf: each typed alternative typed, each judged one InState of a judged state of its own; only when every one is judged, what all need | `patterns alternatives` |
| An act only officials tell apart, done through contact ("may not grab, grasp, attach to, strike") | MUST_NOT with no demand, the contact it needs in `conditions`, the act in the label; statement `demand` JUDGED. Never the contact as the demand (it forbids driving on the carpet) | `patterns grab` |
| "In more than one direction (over more than 1 side) at a time" | a part per side for what lies beyond it, a COUNT per robot most 1 | `patterns one direction` |
| "Items also fully supported by this element", whoever owns them | two robot states (on its own, on its opponent's), named Copy OWN and Copy OPPONENT | `patterns whoever owns` |
| Copies of one thing at different stated places ("hooks at 1, 2 and 3 m") | a Location per copy, never several Dimensions of one row | `patterns at different places` |
| One rule's overlapping bounds, "per additional" item | a Limit per bound, one Exclusive over them | `patterns per additional` |
| A table counting items per holder ("per breaker") | holders first; each item part_of its holders (`check` notes empty-holder) | `patterns per breaker` |
| A fact "because of rule N" in another reading ("a robot awarded the bonus because of a rule-N violation") | a declared state, citing both | `patterns because of` |
| Copies of a part around the whole ("in 3 places about a quarter turn apart") | COUNT and ANGULAR_SPACING Limits on the part | `patterns quarter turn` |
| "Apart from each other", "either robot has moved", inside a state between two robots | Tested.OTHER_ROBOT: the size's reference, and a second InState on it | `patterns each other`, `explain Tested` |
| "Until it touches anything else" (a state that ends for good at a contact or place) | that contact in `ended_by`, never the present contact alone | `patterns until` |
| "Both alliances each ..." | a CountAtLeast with `whose` EACH_ALLIANCE, never a state testing the other alliance | `patterns both alliances` |
| Points by the setting of the element a robot is on | an element state per setting in the robot state's Touches; one Award per value | `patterns setting` |
| "Approximately N" in a bound or definition | the stated number; the latitude is the judge's; a stated tolerance is `tolerance` | `patterns approximate` |
| "If strategic", "to gain an edge" in a cost | Trigger.GAINS_ADVANTAGE | `patterns strategic` |
| A second card in a match becomes a worse one, from any rules; cards to the whole alliance in playoffs | an AddsUp per match level; the log lists each card as given | `patterns second card`, `explain AddsUp` |
| One number on each of several counts ("7 on each level"; "on 3 of them") | one CountAtLeast with `each`, counted by the bonus | `patterns each level` |
| Robots counted on the same copy ("2 robots from one bar") | a Measured COUNT per (EACH_ALLIANCE, that Thing) | `patterns same perch` |
| Pairing by position with one value ("under the lit lamp") | an element state per position pair, ONE robot state touching any, one Award | `patterns paired` |
| A section adds a condition its glossary leaves out | no Dispute: the row has both, citing both | `patterns leaves out` |
| "If a robot not meeting part B plays the match" | a tier with when WHOLE_MATCH on the start rule | `patterns plays the match` |
| "Intentionally" inside a definition of a state | the contact typed, the intent the officials' (in the quote) | `patterns definition` |
| A state defined by its owner, used from the other side ("scored in an opponent's bin", "de-score") | one state; Copy(state, OPPONENT) at the rule | `patterns scored in an opponent` |
| "That robot" inside a piece state ("besides that robot", "solely supported by that robot") | the robot bare in the piece state's Touches | `patterns besides` |
| Allowed numbers per kind ("A/B 2100-2110; A 2200") | one Limit on a GROUPING of kinds; `Bound.only` | `patterns port` |
| What teams do with the robot at an event, printed among robot rules (pit hours, re-inspection) | OUT_EVENT, with its reason | `patterns pit` |
| "Only these X" (an allow-list of one kind of item) | the kind in `among`; the actor who obeys | `patterns only` |
| "Shall not be modified, except as follows" on a kind another rule allow-lists | a MUST_NOT; exempt parts in `excludes`; kinds of work in the quote; never a second allow-list on that kind | `patterns modified` |
| People of any team of one's alliance ("a member of its alliance", "its partners") | a GROUPING of the per-team roles, EACH_ALLIANCE, named Copy(it, OWN) | `patterns partner` |
| The manual's own name for a thing, place, piece or scoring row | `term`: the glossary term as printed, or the scoring row's own cell; Blank.NOT_STATED for parts and spaces named in ordinary words | `explain Thing.term` |
| When a scoring occurrence counts ("through the sensor array", "if it enters", "at any point during", "assessed after 0") | `Award.credit_event` | `explain CreditEvent` |
| A size of the robot the manual never bounds (no height limit in play) | a NotStated row with its reason; no numbered rule as its only source | `explain NotStated`, `explain Need` |
| "Another robot that itself qualifies" | ThisState in the state's own list | `patterns itself` |
| "The area in which they started", "waiting behind the line at the start" | a state with `decided_at` | `patterns started` |
| A table cell merged over several rows, or past a page break | a GROUPING for rows naming things; one Limit per band | `patterns merged` |
