# Pass 2: the full stock list

What to write into the Pass 2 ledger (a scratch file, not the season) before any row. SKILL.md keeps the
essentials; this is every item, each with the `patterns` words to ask. Examples are from the invented game.
The ledger is done when every item below has its entries (or "none in this manual").

## Rules, tables, words

- **Every numbered rule**, with section, page, and a first scope call by what it governs: in (play, scoring,
  field, pieces, what the robot is) or out (event, tournament, conduct, what teams do with the robot at an
  event; `patterns pit`, `patterns event`). What people at the field may do around a match, numbers about the
  robot checked at inspection, and cards that add up within one match (`patterns second card`) are in. Write
  the reason for each "out"; it goes into the season as a `# READING:` line at that Source (the coverage word
  says only which kind of "out"). An in-scope rule with an event act inside it ("allowed once shown to the
  inspectors", an item about charging in the pits): the rule is in, that item's statement is OUT_EVENT
  (`patterns inspectors`).
- **Every table and figure** with its page marker, and whether it holds numbers a row needs. List the tables
  with `python -m game_model table manual/manual.md` (number, page, caption); a figure's numbers are read from
  its PNG.
- **The glossary terms** and the field, piece and robot sections' named things and areas, each term with its
  definition as manual.md gives it (often a table: `table manual/manual.md Glossary`, one row per term, each
  with its own page). Copy each term as printed (singular or plural): it becomes the `term` of the one row it
  names (SKILL.md, "Keeping two authors consistent").
- **The document itself**: the address its publisher gives, if the brief or the manual records one, the PDF's
  SHA-256, and the issue date of every document you were given (for `Game.evidence_cutoff`). Each one not
  recorded anywhere you may read: "not stated" (`explain Document`).
- **Section sentences that bind many rules** ("the rules in this section apply ...", "unless otherwise noted",
  "these rules hold whenever the robot is at the event": `when` ALWAYS) and **sentences on how numbers are read** ("sizes in
  this section are nominal", "measured with a tolerance of ...": `patterns tolerance`).
- **Words that recur in costs** ("repeated", "continuous", "egregious", "if contact", "considered") and the
  word that joins each escalation: "plus", "and", "an additional" (given as well: ADD) or a cost named alone
  (instead: REPLACE) (`patterns plus`).
- **Rules that only permit** ("X may also be fitted"): note the rule each one loosens.
- **Two rules on one bound** ("at most 1.2 m tall when it starts" and "at most 1.2 m tall"): note both keys;
  one Limit will cite both (`patterns same bound`).

## Owners: decide them here, once

- **Who owns what**: for each named thing, area, piece and role: SHARED, each alliance's, each team's, or each
  robot's (`explain Belonging`). Decide it now; it fixes every Copy later. For anything an alliance has
  several of (stations, consoles, start spots), search the rules for "to which they are assigned", "their",
  "of that team", "its own": then each TEAM owns one (EACH_TEAM, 1 copy), not the alliance three. Three
  readers in one round wrote such a station EACH_ALLIANCE first; nothing refused it, and "the station they are
  assigned to" then meant any of three (`patterns assigned`).
- **People of any team of one's alliance** ("a member of its alliance", "its partners" said of people): the
  roles belong to each team, and on such a row Side.OWN is that team only, so write a GROUPING of the roles that
  belongs EACH_ALLIANCE and name Copy(it, OWN) (`patterns partner`). Found by one reader in the last round by
  reasoning about `belongs`; nothing pointed to it.
- **Groups the rules name** ("robots and consoles", "a team member", "the parts in this table") and the rule
  that names each: a GROUPING, so a rule on the group binds each member (a "team member" Thing would not bind
  the drivers).
- **Wholes less some parts** ("the robot (excluding its bumpers)", "only via its bumpers", "outside its frame
  (except its bumpers)"): one Thing each, part_of the whole, with `leaves_out` (`patterns via bumpers`).
- **Marks on the robot** (team numbers, logos, tape on its parts): ROBOT_PART, never MARKING (a field thing;
  refused on a robot). **People picked out by a size** ("individuals taller than ..."): a PERSON Thing with a
  HEIGHT Dimension (`patterns taller`).
- **What stands beside a whole but is not part of it** (a feeder beside the field that a rule treats as
  outside): part_of only what the manual says.

## Places, positions, elements

- **Positions the rules pair** ("the robot below the target that was hit"): the figure's numbering of each
  position, so each becomes a Thing (`patterns paired`).
- **Field elements whose state matters** ("damaged", "full", "open", "level"), shared or each alliance's: each
  becomes an element state (`explain Actor`).
- **Two sizes of one measure on one thing** ("inside diameter", "outside diameter"): a FEATURE per place
  (`patterns diameter`).
- **Spaces outside the field and openings into it** ("anything outside the field except contact inside the
  hatch"): Zones, so contact can be `within` them (`patterns outside the field`).

## States and time

- **Qualities of one copy of a part** that a rule tests ("provided its breaker is the lowest that works",
  "with its selector off", "if it feeds the pump"): each becomes a part state (`explain Actor`,
  `patterns provided`). Also team equipment's own states ("connected to another network"), and a part's
  relation to its own robot ("a part that came off its robot": the robot bare in the part state,
  `patterns came off`).
- **Joins of different kinds**: every definition or condition met "A, or B" where A and B are of different
  kinds (contact and support, a place and a state), and every cost "if A and B" (`patterns any of`, `patterns
  and again`); every state that ends by time or by count, and whether a grace follows one end or both.
- **Weight borne, not contact** ("supported by", "fully supported by", "resting on", "suspended from", "not
  supported by a robot of its alliance"): list every place the words appear; each is Touches.support SOME or
  ALL, its statement condition SUPPORT (`patterns supported`). Where a sentence joins contact and support
  ("contacting only X and items fully supported by X"), note which words are which.
- **Counts collected and spent** ("must have 2 stored to start", "uses them"): a Store (`patterns spent`).
- **Words of time and comparison**: "at any point during" (`patterns any point`), "the alliance that scored
  more" (a state only one alliance holds), values in periods that differ by a state ("open in rounds 2 and 4
  for the leader"), and team choices about field elements that points depend on (`patterns picks`).
- **States fixed at a moment** ("waiting behind the line at the start", "the area they started in"): a state
  with `Observed.decided_at` (`patterns started`); a state officials or the field declare once with nothing
  to test ("sitting out this match, declared before it", "the alliance found to score more in the opening"):
  `decided_at` that moment, no conditions (`patterns declared`).
- **States used after their own time** ("a partner pushed in violation of rule N", where rule N binds in a
  window that ends before the scoring check): write down both moments; such a state is `ever_in`
  (`patterns violation`).
- **States defined through themselves** ("touching only ... another robot that itself qualifies"): ThisState
  in the state's own list, held once by the union when there are cases (`patterns itself`).
- **Timed counts with pauses and a final end** ("pauses once apart until the pinning robot moves back, ends if
  apart more than 3 s; ends for good if the pinner is pinned"): one state. Write down, per criterion, what
  STARTS the count (`begun_by`, the pin's contact), what PAUSES it, what RESUMES it and by WHOSE movement
  ("the pinning robot", "both robots", "re-pins"), and how long a pause may last: each such pause is a Pause
  (`patterns pauses`); a plain "pauses while" with nothing stated a condition held False; a final end
  `ended_by`. Then the answer to each case (pin, back off 1 m, pin again; the pinned robot comes back; a re-pin
  inside and outside the time) from the manual, run through `timeline` once the rows exist. In a
  state between two robots, "each other", "either robot" and "by contact" mean the robot it is with:
  Tested.OTHER_ROBOT, touched in its contact (`patterns each other`, `patterns by contact`). A state that
  ends for good at a contact ("until it touches anything else"): `ended_by` (`patterns until`). A state
  touching a robot that is somewhere ("contacted by an opponent whose bumpers are in its zone"): that robot's
  own state in Touches.things (`patterns contacted by`).
- **Definitions read from another side**: a scoring state defined by its owner ("scored in a bin: not
  touching a robot of that alliance") that a rule uses from the other side ("may not touch a ball scored in an
  opponent's bin", "de-score"), and "that robot" inside a piece's definition ("until it touches anything
  besides that robot"). Each stays ONE state: Copy(state, OPPONENT) from the other side, the robot bare inside
  a piece state (`patterns scored in an opponent`, `patterns besides`).
- **Exceptions for one situation of the one tested** ("walking over it is not climbing"): a state of its own,
  held False in the rule's conditions; never `excludes`, which leaves out things, places, routes, and pieces or
  parts in a state (`patterns exception`).

## Clock, scoring, context

- **The match timeline**: phases, pauses, windows, grace times (the clock counts any pause).
- **The scoring table and the penalty table.** For each scoring row, its own cell (the `term` of its Awards)
  and the words that say when an occurrence counts: through a sensor, on entering, kept once reached, or
  assessed after the period (`explain CreditEvent`).
- **The robot envelope** (`explain Need`): the part roles (`explain PartRole`: the perimeter, the bumpers, the
  battery and every part a weight rule leaves out) and, for each size the needed list asks (starting perimeter
  and height, height in play, extension beyond the perimeter at the start and in play, the bumpers' heights,
  the mass), the rule that bounds it, or "none" with where you looked: it becomes a NotStated row.
- **Context the values depend on**: kinds of event the manual gives other numbers or rules for ("at
  championship events", "events held in ..."; `patterns kind of event`), plus one for every other event when
  the general column has no name of its own (a match log at an ordinary event must name it), and states that
  scoring needs or must not have ("while boosted", "if it led the opening"; `patterns while boosted`). Each
  becomes a row before the values that depend on it. A value that depends on which kind of part a robot uses,
  where the part kind depends on the event: two rows apart (`patterns link kind`).
- **Credits that are not match points or ranking points** (`patterns credit`).
- **Values per counted item past a number** ("2 points for each additional robot on a bar"): the state that
  counts them, its Award's `each_beyond` (`patterns additional`).
- **Occurrences made of groups of items** ("3 adjacent slots in a row make a chain; a crate counts in one chain
  at a time; chains counted to give the most"; "one stack per 3 crates"): the count's `groups`, RUNS or SETS
  (`patterns adjacent`). Note which copies are neighbours (the line and its numbering) for the log.
- **Totals over several items** ("together", "in all", "everything presented"): `per` EACH_ROBOT on the group,
  never EACH_ITEM (`patterns a total over`).
- **Allow-lists of how pieces move** ("may only be introduced through", one per kind of piece): each names
  its kind of piece in `among` (`patterns through the hatch`).
- **One number applied to each of several counts** ("at least 7 on each level", "on 3 of the levels"): one
  threshold with `each` (`patterns each level`), never the number once per level.
- **Penalties that add up within a match** ("a second card in a match", "cards count for the whole alliance in
  playoffs"): AddsUp rows (`explain AddsUp`).
- **Notes that only vary a stated number** ("may fluctuate by about 10"): no Dispute; the row keeps the
  stated number and cites the note (`patterns fluctuate`).

## Robot tables and lists

- **Tables of allowed numbers whose rows name kinds** ("A/B 2100-2110", "A 2200"): one Limit on a GROUPING of
  the kinds, `Bound.only` on the single-kind rows (`patterns port`), each number once; read each kind as
  printed.
- **Allow-lists of one kind of item** ("only motor kinds M1 and M2", "only these controllers"): write down the
  kind each ranges over; it becomes a Thing in the Requirement's `among` (`patterns only`).
  One kind has one allow-list. "Shall not be modified, except as follows" on a kind that already has one (the
  motors, the control devices) is `patterns modified`: a MUST_NOT, the exempt parts its `excludes`, the kinds
  of work allowed in the quote. A second allow-list of change states over the same kind would forbid every
  listed model (each list forbids what it does not list); `check` accepts both, so nothing else will say so.
- **Loads a table allows on several holder kinds** ("Yes" under two controller kinds): the load is part_of
  each (`patterns several kinds of holder`).
- **Every table that counts per holder** ("per breaker", "per channel", "per controller"), wherever it is printed:
  list the holders and which items each holds, so all are written in Pass 5 before the first item table
  (`patterns per breaker`).
- **Lettered acts officials judge** ("may not grab, grasp, attach to, strike"): note each as JUDGED with the
  contact it needs, so none becomes a contact demand (`patterns grab`).
- **Ratings the robot rules bound** ("stall current", "mechanical output power", "rated input power ... at 12
  V"): the measure (OUTPUT_POWER is mechanical, POWER electric), basis STATED_BY_MAKER, and the voltage as a
  Measured condition (`patterns stall`).
- **Copies of a part placed around the whole** ("in at least 3 places about a quarter turn apart"): COUNT and
  ANGULAR_SPACING Limits on the part (`patterns quarter turn`).
- **Relations to a value the manual does not print** ("a rating equal to the one marked on its holder"): a
  Requirement naming both things (`patterns marked on`).
- **Branches by a part's revision** ("for revision 1.5: ...; for 1.0: ..."): a Measured VERSION condition on
  that part (`patterns revision`).
