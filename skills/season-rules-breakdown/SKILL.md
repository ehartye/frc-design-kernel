---
name: season-rules-breakdown
description: Breaks one robotics-competition game manual down into a game_model season file, pass by pass, so that two agents reading the same manual write the same rows. Covers what to take stock of first, the order of passes, how to split one provision into its parts, how to treat definitions, notes, tables, figures, cross-references, exceptions and defaults, how fine to split, and how to check the work as you go and at the end.
when_to_use: Use when starting a new season's rules, describing or entering a game manual in game_model, turning a rulebook into rows, filling in or finishing a season file, or reviewing a season before release. Trigger phrases include "new season", "describe the manual", "enter the rules", "break down the manual", "write the season file", "rulebook to data model".
---

# Breaking a game manual down into a season

The package `game_model` is the authority on the format: what each type and field means, which phrasing goes
where, what each check demands. This skill is the way of working. It never repeats the format; it tells you
which command to ask. Keep these open:

- `python -m game_model guide` (the model, WHERE A RULE GOES, the reading rules)
- `python -m game_model patterns WORD` (a manual phrasing to its place; `patterns` alone lists all)
- `python -m game_model explain NAME` (any type, field, word list or quantity, with its unit)
- `python -m game_model example` (an invented season to copy from)
- `python -m game_model check FILE`, `todo FILE --manual manual/manual.md` (problems; what is not entered)
- `python -m game_model quotes manual/manual.md --out season/quotes.json` (every rule's words and page)
- `python -m game_model table manual/manual.md ["Table N-M"]` (the tables: each row's page, entries, merged
  cells filled in, exact quote)
- `python -m game_model score`, `cost`, `robot`, `applies`, `timeline` (behaviour checks; `timeline` follows
  a count that begins, pauses and ends through a worked case)
- `python skills/season-rules-breakdown/references/check_statements.py` (the statement ledger against the season)

**Scope.** The brief names the kinds of rule in scope (play and scoring, field and pieces, robot rules); the
package's scope words (`explain Coverage`) say which kind each rule is. Judge a rule by what it governs, never
by the section that prints it: what the robot IS (parts, sizes, settings, materials, cost, who made its parts
and when) is a robot rule; what teams DO with it at an event (work on it only in pit hours, get it inspected or
re-inspected, present it powered off, bring a student) is an event rule, OUT_EVENT. Where the brief names a rule
or kind those words put out, the brief wins, and a rule it puts in scope that has no place is a roadblock (a
PLACEMENT finding), never OUT_EVENT.

**Where you write.** Only inside your working folder: build every path from it, never from `..`.

**What you read.** Only the converted manual, `manual/manual.md`, and its `manual/figures/` (Pass 0 makes them;
never the PDF or a text dump). A page is the `<!-- page N -->` marker before the words (the PDF's page N); a
table is its HTML table (`rowspan`/`colspan` for merged cells, one table even over a page break); `~~words~~`
are struck out, so deleted; a `> **Box**` blockquote is the box beside the rule; a figure is an image with a
one-line description: open the PNG for any number or label a row needs.

The goal is not only rows that pass `check`. It is rows that decide cases the way the manual does, written the
way any other careful reader would write them.

## The three habits that matter most

1. **Read the whole provision before writing any of it**: the rule text, its lettered items, the note or box
   beside it, the table or figure it points at (the HTML table; the figure's image), and its violation line.
   Notes, boxes and examples are official text.
2. **Split each provision into statements before any row** (Step 6; the format is in
   `references/statements.md`): one record per obligation, prohibition, limit, permission, fact or value, with
   the exact words, closed words for its kind, and the rows it became. Then find a field for each part with
   `guide` and `patterns`. A part with no field is a finding with its layer, never a label.
3. **Check by behaviour, not by looks.** After each group of rules, ask the tools a question whose answer you
   worked out by hand from the manual (`cost`, `robot`, `score`, `applies`). Rows that pass `check` and
   give the wrong answer are wrong.

## Passes, in order

Each pass ends with a check. Do not start a pass until the one before it is done. There is no time budget:
finish every pass; a season half described is not a result. **The passes are the
order; inside each pass, go through the manual in its own order.** A brief that says "work in manual order"
means this too: Pass 4 writes the clock and every penalty kind first because rules everywhere point at them,
even when the manual prints them later. If you must stop early (a roadblock), stop inside the pass you are in
and say which pass and which provision.

| Pass | What | Done when |
|---|---|---|
| 0 | Convert the manual PDF (skip when `manual/manual.md` is supplied) | the audit prints `audit passed: manual.md is ready for use.` |
| 1 | Learn the format | you can place 10 sample phrasings without looking |
| 2 | Take stock (no rows), then probe the hardest provisions | the ledger is complete; every probe has a place or a layer |
| 3 | Sources and scope | `todo --manual` shows NO_SOURCE 0 |
| 4 | Clock and penalties | `check` reports no phases or control problem |
| 5 | Named things, zones, pieces | every glossary and field noun has a row or a reason |
| 6 | States and scoring | `score` on your hand-worked match equals your hand total |
| 7 | Rules, in manual order: statements, then rows | the statement check shows NO_STATEMENTS and NO_ROWS 0; `check` clean |
| 8 | Cross-references and costs on many rules | every "see", "per", "any rule" has a place |
| 9 | Behaviour checks | every scenario's answer matches your hand answer |
| 10 | Finish | `check` clean; `todo` NOT_ENTERED, NAMED_ONLY, NO_SOURCE 0; the statement check clean |

### Pass 0. Convert the manual (first, before anything else)

You receive the manual as a PDF. Convert it into `manual/` exactly as `references/manual-conversion.md` says,
to its end: convert, describe every figure, embed, verify every table against its image, audit. Do not repeat
or shorten that procedure here, and never fix `manual.md` by hand; a converter failure is reported with its
message, never worked around by reading the PDF. From then on read only `manual/manual.md` and
`manual/figures/`; the PDF is never opened again.

**Done when** `python skills/season-rules-breakdown/scripts/manual_audit.py manual MANUAL.pdf` exits 0 and
prints `audit passed: manual.md is ready for use.` When `manual/manual.md` is supplied already converted (with `manual/figures/`), this pass is done:
start at Pass 1.

### Pass 1. Learn the format (about 30 minutes)

Run `guide`, read `example` from top to bottom, run `types` and `types --fields` (every type's fields and
every word list on one screen: no dump of your own), and read `references/statements.md`. Do not read
all of `patterns` (it is long): look up words as you meet them. Then cover the screen and say where each of
these goes; check yourself with `patterns WORD`:
"(nominal)", "unless in zone Z", "either sold as X or measuring Y", "may not cause ... to move", "their",
"opposing", "If repeated", "if contact with an opponent", "considered to have", "only these parts".

**Done when** you can name the place for all ten, and you know the four condition kinds, the four tier
effects, what a Copy is (`explain Copy`), and which fields take a row bare because they are about the tested
one itself (the guide's WHOSE COPY lists them; every other field that accepts a Copy needs one).

### Pass 2. Take stock before writing (the inventory)

Read the whole manual once, quickly, writing nothing into the season. Make a ledger (a scratch file, not the
season) with:

- **Every numbered rule**, with section, page, and a first scope call by what it governs: in (play, scoring,
  field, pieces, what the robot is) or out (event, tournament, conduct, what teams do with the robot at an
  event; `patterns pit`). Write the reason for each "out" (a `# READING:` line at its Source later).
- **Every table and figure** with its page marker (`python -m game_model table manual/manual.md` lists the
  tables), and the glossary terms with their definitions (`table manual/manual.md Glossary`).
- **Who owns what**, decided once: SHARED, each alliance's, each team's or each robot's (`explain Belonging`).
  For anything an alliance has several of (stations, consoles), search the rules for "to which they are
  assigned", "their", "of that team": then each TEAM owns one. Three readers in one round got this wrong
  first, and nothing refused it. People of any team of one's alliance ("a member of its alliance", "its
  partners" said of people) are a GROUPING of the per-team roles that belongs EACH_ALLIANCE, named
  Copy(it, OWN): on a row that belongs EACH_TEAM, Side.OWN means that team only, and no side means "the other
  teams of my alliance" (`patterns partner`).
- **States, places and parts** the rules define or test, with their time (only then, fixed at a moment,
  from a moment on, ended for good), the groups the rules name, and wholes less some parts.
- **The clock, the scoring table, the penalty table**, the words that join each escalation ("plus", "and"
  add; a cost named alone replaces), and the context values depend on (kinds of event, states).
- **Everything else in `references/stock-list.md`**: go through it item by item; each item names the
  `patterns` words to ask. An item with nothing in this manual says "none".

Read numbers as manual.md prints them: fractions are characters (`40⅜ in.`) or `<sup>1</sup>/<sub>8</sub>`
(one eighth), symbols stay (`≤`, `Ω`, `°`: copy them from `quotes` or `table` output, never type them). Read a
table through `table` (never a reader of your own): each row's page, its entries (split at `<br>`), its values
with merged cells filled in, and its exact quote.

**Then probe the hardest provisions** (30 minutes, in `scratch/probe.py`, not the season). From the ledger pick
the five to ten provisions that look hardest: scoring definitions built from other states ("not already
scored elsewhere", "touching only ..."), acts that count only in a window, "both alliances each", points that
depend on a team's setting of an element, states defined by a count ("controlling 2 or more"), exemptions
copy by copy, and anything you could not place in Pass 1. Write each as rows in the probe with the fewest
supporting rows it needs (the rows of the provision itself; what it only names may be a bare row citing one
Source; a probe that needs most of the field may load the season file with `runpy` and add its rows), using the
ids the season will use, write its statements first, straight into
`season/statements.jsonl` (Pass 7 then keeps them, never writes them twice), and run `check` on it, `score` on
a hand-worked log, and the statement check on the probe file (`check_statements.py season/statements.jsonl
scratch/probe.py --rules KEYS`: only the probed rule keys count for NO_STATEMENTS and UNTRACED), and `cost` on
each escalation of a probed rule with tiers (each fact alone, then together). For each probe ask the case
question: does the typed definition decide an
ordinary case the way the manual does (two robots that touch each other, a person who has walked away, a
partner pushed earlier and checked later, a pin ended one way and restarted, a third robot standing close to
the two a state is about, a part that may not touch where another part may: a frame resting where only the
bumpers may, a count above the threshold: three robots where two earn it once, copies of a part bunched on
one face, a thing that touches without holding up and one held up without touching: "supported by" is support,
not contact, `patterns supported`; an item that meets only case A of an "or" and one that meets only case B; a
rule on an element robots always touch or rest on, such as the carpet, and a robot touching an element without
the act a rule forbids (grabbing): neither may break it; each end of a state that ends by time
or by count, and what still counts after each)? For every state with a time, ask when the rows that name it are checked; for every count that
begins, pauses, resumes or ends, work each case's answer from the manual first, then write it as a case and
run `timeline FILE STATE CASE.json` (`timeline FILE STATE` lists the facts). The cases: pin, back off without
contact, pin again; separated, then the PINNED robot comes back (the words time the separation, `ends_after_held`,
or the pause, `ends_after`?); separated, then the pinner comes back; a re-pin inside and outside the stated time;
one criterion's pause followed by another's; the pinner pinned.
Every answer must match. For a count in groups ("3 adjacent ... make one"), `score` a log listing which copies
hold ("1-5", "1, 2, 4, 5"). A form that passes `check` but decides such a case wrongly is not a place. A provision with no place found now is reported now, with its layer (`references/statements.md`),
before hundreds of rows depend on the passes after it. Probing late rules before early ones is this method's
order, not a break from "the manual's order": the probe tests the format; Pass 3 on writes in manual order.
If your instructions say to stop at the first roadblock, stop there and list the probes not run. If you stop here, the ledger, the probe and its statements
are what you hand over; the season file starts in Pass 3.

**Done when** every numbered rule has a scope call, every table and figure has a page, every noun has an
owner, every item of `references/stock-list.md` has its entries or "none", and every probe either loads with `check` clean or is written up as a finding with the provision and
what you tried.

### Pass 3. Sources and scope

Write the Document row and one Source per numbered rule (in or out of scope), plus one per section, table,
figure or glossary entry a row will cite. The Document's `location` is the address its publisher gives, as the
brief or the manual itself records it; when none is recorded, Blank.NOT_STATED and a reading line saying so (never
an address from memory). Its `sha256` is the digest of the exact PDF you were given (the brief's, or
`sha256sum MANUAL.pdf`), so a reader can tell that file from another edition.

`python -m game_model quotes manual/manual.md --out season/quotes.json` gives every numbered rule's words and PDF
page (from the page markers; markup removed, its boxes, items and tables included; the same text the statement
check reads), in UTF-8: write the Sources by a loop over it, never with a reader of your own;
`references/statement_kit.py` writes the ledger the same way. A table, a glossary entry or a table cited as a
Source takes its words and page from `table` (a glossary row's page is that row's own).
Quote the words exactly; keep the key as printed. A very long rule: quote every sentence a row needs and its
box, marking each cut with "...", never a paraphrase. Words printed only on a figure (a label, a number) are
read from its PNG and quoted with read_from IMAGE. Mark out-of-scope sources now (`explain Coverage`), each with its `# READING:` reason. A box or note inside an
out-of-scope rule that an in-scope rule points at gets a Source of its own (`patterns box`).

**Done when** `todo FILE --manual manual/manual.md` shows NO_SOURCE 0 and every OUTSIDE has the reason from your
ledger.

### Pass 4. Clock and penalties

Game, the Periods (phases tile the clock; a pause or a delay between phases is a phase with no
control; named stretches with values of their own are windows), every Penalty kind, and every EventKind from
the ledger. Write these first even if the manual states them late. `Game.evidence_cutoff` is the last issue date
of the documents you read (the manual, and any update or answer the brief hands you), as the brief or those
documents state it: never worked out from another date the manual prints (the day it was presented is not an
issue date). When nothing states one, Blank.NOT_STATED with a reading line. A Penalty row citing the rule that
names it does not enter that rule: `todo` shows it NAMED_ONLY until its demand is written.

**Done when** `check` shows no `phases`, `control` or `one-game` problem, and the last phase ends at
`Game.match_end` counting every pause.

### Pass 5. Named things, zones and pieces

From the glossary, field, pieces and robot sections: a Thing, Zone or Piece for each noun the rules use, with
the owner from your ledger. Then what those sections state about them: sizes (Dimension), starting pieces
(Supply), positions (Location), how pieces move (Route). A whole before its parts. A FEATURE only when a size is
measured from a point, edge or face. A group the glossary defines (a word for several kinds of piece) is
written here, after its members; a group only a rule names waits for that rule, listing members that already
exist. Items that only a rule or its table names (the kinds of motor, controller
or fuse a robot table lists) are written at that rule in Pass 7, by the loop over the table, not here. But
every HOLDER a robot rule or table counts items on (a circuit, a controller, a channel: "per breaker", "per
controller") is written here, from your ledger, even when the rule that defines it comes later: rows point
only at earlier rows, so a load written in Pass 7 needs its holder already made (cite both rules). Read every
table that counts per holder first (a breaker table two sections on counts the same devices): each item is
`part_of` every holder it may sit on, or nothing counts it (`patterns per breaker`).

Give each row its `term` as you write it (the rule is under "Keeping two authors consistent"), and each robot
part a rule sizes, places or weighs apart its part role (`explain PartRole`): the outline the rules call the
robot's or frame's perimeter, the bumpers, the battery, and every part a robot mass limit leaves out (the
battery's connector half, an event's tracking tag, the operator console). One Thing plays each role: where a
weight rule leaves out an assembly (the battery with its leads and connector half), the assembly plays the role,
not the bare battery inside it. `check`'s needed list (`explain Need`) names every role and every size of a role
the answers ask of a season (the starting perimeter and height, the height in play, the extension beyond the
perimeter at the start and in play, the bumpers' heights, the robot's mass). A size the manual never bounds
(no height limit once play starts) is a NotStated row (`explain NotStated`) with its reason in plain words
(what bounds it instead, where you looked): cite no source, or the section that shows the absence with a
statement naming the row; never only a numbered rule, which `todo` then counts NAMED_ONLY.

**Done when** every noun in the ledger has a row (or a written reason it needs none), and `check` is clean
with no `empty-holder` note.

### Pass 6. States and scoring

Every state or action the rules define, scored or not, is an Achievement of whoever or whatever is in it
(robot, person, piece, field element, alliance). A robot's or person's state says where it is and what it
touches as its `conditions` (InZone, Touches: "bumpers partly in the zone", "touching only A and B"), never in
words. Write the states that scoring depends on first ("boosted", "led the opening"); an action worth
different values while a state holds or not is one Achievement per value, the state in its `conditions`.
Items collected and later spent are a Store, written after the achievements that fill and use it. Thresholds
and results are Achievements of the alliance; their other values (once something is reached, per kind of
event) are `instead` entries, general first. A state checked at a moment no sentence gives is checked at the
end of its award's last credit period; "at any point during" is `any_moment` on its CheckedAt. Piece states
pick out some pieces of a kind, with their own place and contact as conditions. A threshold over some periods
counts their Awards; when the periods differ by a state, it counts the Awards of every case, once. A state
only one alliance holds says so (`one_alliance`). A team choice about a field element that points depend on is
an element state per option, named in the scoring state's Touches (the element it is on), so each value is
written once. A state's conditions use the four kinds a rule's do: what it has (a Measured COUNT), another
state of the same one (a piece "not already scored elsewhere": InState holds False), the state of the element
it touches (Touches) or of one it does not (InState). An act or state that is only itself at a stated time
("in the first 30 s of Main") says so in `Observed.when`; "both alliances each did it" is a CountAtLeast with
EACH_ALLIANCE. A state defined through others of its kind: write the union first when there are sibling
cases (per position or per value), and let the cases name it: the union holds every condition the cases share
(an "only contacting A, B, C" list, once), and each case is InState of the union plus only what differs;
"another robot that itself qualifies" is ThisState in that list, never words (`patterns itself`). Cases of
different kinds (a place in one, support in another): the cases first, the union one AnyOf (`patterns any of`). A state
fixed at the start ("started in the side station") has `decided_at`, so it still holds after the one in it
moves; one that counts once it has held ("pushed in violation of rule N", checked later) has `ever_in`; a
timed state's final end ("ends if the pinner is itself pinned") is `ended_by`; a count begun by one thing that
then runs on others, touching or not, has that thing in `begun_by`; a pause the manual gives its own
resumption or end ("until the pinning robot moves back", "a re-pin within 3 s resumes it") is a Pause
(`patterns pauses`); and "a pinned robot" is InState of Copy(pin, OPPONENT) (`check` reports a state with
`when` that can never hold where it is used). Points "for each robot beyond the first" on one bar are the
Award's `each_beyond` (`patterns additional`); "3 adjacent ... make one, each piece in one" a count in
groups (`patterns adjacent`). Write each
definition from the
side of the one it is about (its own goal, robots of its alliance, that robot bare in a piece state); rules
that use it from the other side name Copy(state, OPPONENT), never a mirrored copy.

**Order inside the pass:** go through the scoring sections in manual order writing the states, then write
the Awards and Caps when you reach the scoring table, which usually comes after the states it values; a
state's value never waits in a quote. A footnote "may increase" beside numbers the table states leaves the
numbers as they are (`patterns may increase`).

Each Award with credit periods takes its `credit_event` from the words that say when an occurrence counts
(`explain CreditEvent`): a piece counted as it passes a sensor ("through the sensor array") is SENSED; "scored
if it enters ..." with no sensor, ENTERED; a state kept once reached ("at any point during", or points removed
if it is undone and restored if it is reached again), REACHED; a state assessed at a moment after the period
("at the end of", "N s after the timer shows 0"), CHECKED. A threshold or result (no `during`) is
Blank.NOT_APPLICABLE. Write the passage you read it from in a reading line at the Award.

**Done when** you wrote a match log by hand from the scoring table (a few of every scoring action, one of
each threshold written so far, the states they need, an award a rule's Deem gives listed with `deemed_by`, and
the kinds of event if any value differs by event), worked its totals by hand, and `score` gives the same totals
(`explain MatchLog`); and every section of Passes 4 to 6 has its statements (the statement check with
`--manual` lists each item of a cited section no statement quotes as UNQUOTED).

### Pass 7. Rules, in manual order

For each numbered rule in order, do Step 6 below: its statements into `season/statements.jsonl`, then the
rows, then each statement's `rows`; never a rule's rows before its statements (if it happened, say so in your
progress notes: the ledger is the trace, and ROW_DIFFERS compares each statement's number and kinds with
its rows). Run `check` and the statement check after every few rules. A group the rule
names is written here, listing its members. Keep a reading log (below) as you go. Statements of the rules
entered in Passes 4 to 6 (clock, penalties, things, scoring) are written in those passes the same way.
Name every row where its words are: what a statement became in `rows`, a helper it only uses in `object` or
`when`. UNTRACED is then a short list of real questions (which words made this row?); never clear it by a
script that appends rows to statements (`references/statements.md`, Tracing).

**Done when** every in-scope numbered rule from your ledger is ENTERED in `todo`, the statement check shows
NO_STATEMENTS 0 and NO_ROWS 0, and `check` is clean.

### Pass 8. Cross-references, and costs on many rules

Only now, with every rule written, go back over:

- **"See rule X", "per rule X", "as defined in"**: the row cites both sources only if it holds facts from both;
  otherwise the pointer stays in the quote.
- **A cost one rule puts on many** ("any rule again may earn a card", "every build rule at match setup"): one
  CostOnRules (`patterns any rule`), listing the rules if not all. Build that list from your ledger.
- **"Only the costliest"** (Exclusive) and **"the forced violation costs nothing"** (Waive).
- **Section sentences** from your ledger: every row of those rules cites the section and has its time; the
  sentence's statement names those rows by `statement_kit.citing(season file, key)`, never a walker of your own.
- **Notes in one rule that change another** (a further threshold, an exception): rows citing that note.

**Done when** a text search of the manual for "rule", "per ", "see ", "section", "any rule" finds no pointer
without a place.

### Pass 9. Behaviour checks

Write scenarios with the answer worked out by hand from the manual before you run anything. At least one per
kind of rule you wrote (`references/checking.md` has the list and the forms):

- a design that passes and one that fails each numbered Limit with a number (`robot`), including the edge
  value and a case where a condition does not hold;
- each rule with tiers: the plain cost and each escalation (`cost --if ... --holds N`);
- each example a note or box gives ("robot A violates, robot B does not") as a scenario;
- a part, a zone and a piece kind through `applies`, to see that the rules you expect bear on them;
- every robot, person and piece state, and every part, equipment and group Thing, re-read against `patterns`,
  starting with those the statement check lists as LABEL_NARROWS: rows written early are where meaning is most
  often left in words ("non-...", "used solely to", "other than", "for device B", "only with its own").

**Done when** every scenario matches. When one does not, fix the rows, never the expected answer, unless a
second reading of the manual shows your hand answer was wrong (then log it).

### Pass 10. Finish

`check` clean (its `needed`, `term` and `one-form` checks included: every needed fact stated or a NotStated
row with its reason) and every note it prints answered (fixed, or a reading line); `todo --manual` NOT_ENTERED 0,
NAMED_ONLY 0, NO_SOURCE 0; the statement check with `--manual` clean, UNTRACED, UNQUOTED and DEMAND_UNSTATED 0
included (`--only KIND` lists one kind in full) (each listed item has its statements, or one OUT_NOT_A_RULE statement
whose quote holds a piece of each background paragraph, cut with "..."), every LABEL_NARROWS typed or with its reading line; every Gap re-read against `patterns` (keep one only if no row can hold the meaning
and nobody needs to calculate with it); the reading log complete. Then report. A release (`guide`, WRITING AND RELEASING) follows only the requester's approval.

## Step 6. Splitting one provision into its parts

Ask these eight questions of the provision (text, items, note, box, table, violation line). The answers are
the statement's fields (`references/statements.md`): write the statements before writing rows. Each answer
then has a row field; `guide` and `patterns` say which.

1. **Who or what** must obey, or is measured? (actor; subject; a group the rule names)
2. **Which kind of demand?** A number a program could check (Limit), or a judgment (Requirement); "only
   these" (an allow-list: of which kind of item? that kind is `among`, the statement's `among` too; a member
   allowed only in one act is that state on the list; one kind has one allow-list, since each forbids whatever
   it does not list: "shall not be modified, except as follows" on a kind another rule already allow-lists by
   model, as the motors, is not a second allow-list of change states over that kind but `patterns modified`, a
   MUST_NOT whose exempt parts are `excludes`, the kinds of work it allows left in the quote, statement `demand`
   JUDGED); a state that must or
   must not hold; an effect brought about, not contact (on a piece, a robot, or a field element, shared or
   not: an element state). Lettered acts under "may not" are each forbidden: one row per item. The
   statement's `demand` says what the WORDS forbid: CONTACT only for touching itself ("may not touch"), SUPPORT
   ("suspending from": HANGING), EFFECT ("damage"), PLACE, STATE, or JUDGED for an act only officials tell apart
   ("grab", "grasp", "attach to", "strike"): its row has no demand, the contact it needs in `conditions`
   (`patterns grab`). A MUST_NOT's demands are enough to break it: name one case each demand forbids (touching a
   rail, driving on the carpet) and ask whether the words forbid it too.
3. **What exactly** is bounded or demanded? (measure and basis: measured, as the maker states it, or as set;
   the state, contact, place or effect; and from whose side: a state the manual defines for its owner, named by
   this rule from the opponent's side, is `id:OPPONENT` in the statement's object and Copy(state, OPPONENT) in
   the row)
4. **When?** (periods, stages; "during the match", "at inspection", "before the match")
5. **Where, or while what?** (conditions: in a zone, touching something, another value in a range, a robot or
   person in a state; for a scoring action, a state of the scorer or its alliance; at which kinds of event)
   Weight borne ("supported by", "fully supported by", "resting on") is a SUPPORT condition, never CONTACT.
   All listed conditions must hold; "or" between cases of any kinds is ONE AnyOf (each case's statement
   conditions tagged "case"); cases that differ only in what is touched are one Touches listing them all. For
   a state being defined, ask the
   same of the one in it: where, touching what (an element in a setting: that element state), how many it
   has, which other of its own states, and its time: only then (`when`), fixed at a moment (`decided_at`), or
   from a moment on (`ever_in`), as the statement's `holds` says; what must hold for it to begin when it then
   runs on other conditions (`begun_by`, a STARTS condition); what pauses it until a stated resumption, by
   whom, and for how long (a Pause: PAUSES and RESUMES conditions); what ends it for good (`ended_by`). In a
   state between two robots, a condition on the other one is on Tested.OTHER_ROBOT, and its contact with
   it is Touches.things=(Tested.OTHER_ROBOT,); in a part state, the robot bare is the one it is part of.
6. **Except what?** (parts or pieces in a state left out: `excludes`; an exception that holds copy by copy on
   a part's own quality ("provided its breaker ...", "if it feeds the pump"): a part state in `excludes`;
   excused breaks: `allowance`, one quality or an Excuse of qualities joined by "and"; "unless in zone Z":
   complementary rows; an exception for one part of the tested one: split by that part, the rest being the
   whole less that part (`leaves_out`; in a state's only-contacting list too: "the legs only via its
   bumpers", `patterns via bumpers`); for one situation of the one tested ("walking over it is not
   climbing"): a state of its own, InState holds False in the conditions, never `excludes` (which takes
   things, places, routes, and pieces or parts in a state), `patterns exception`). A rule that only permits is
   an exception to another rule: write it there (an allow-list member or an `excludes`), citing both.
7. **What does breaking it cost?** The plain cost, then each "If ..." as a tier. The manual's word decides:
   "plus", "and", "an additional" ADD (a tier with only the added cost); a cost named alone after the first
   ("minor. Major if repeated") REPLACEs; "and for every 3 s a major" is one tier holding both, the major with
   Every; a card or disabling on top ADDs; scoring effects ADD alone. Each "If" is a trigger word, a typed
   fact about the violation (contact, place, state, effect), or, only when neither fits, words; "if A and B"
   is one AllOf of both (`patterns and again`), and `cost` with each alone must not give that tier. "At the
   official's choice" is the tier's `officials_choose`. "One more for each contact while ..." is its own row.
8. **What does it define on the way?** Numbers inside a definition (Dimension), an unnamed area or time (its
   own Zone or window), an unnamed state (its own Achievement, of a robot, person, piece or field element), a
   group (a GROUPING at this rule), a count collected and spent (a Store).

**How fine to split** (so two readers agree):

- Start from **one row per numbered rule per kind of demand**. Split further only where one of these differs
  between parts: the row type, the actor or subject, the time, the conditions (each "or" case), or the cost.
- Lettered items that differ in none of those stay in one row: their nouns go in the list fields
  (`involves`, `excludes`, `members`, ONLY_THESE items). Lettered acts that are each forbidden ("may not: A.
  climb, B. hang, C. damage") differ in their demand: one row per item, ids ending `-a`, `-b`, `-c`, since one
  row's demands must all hold together.
- A table whose rows overlap ("up to 10 A", "up to 2 A") is read as disjoint bands: the narrower row governs
  its band (`patterns overlap`).
- Never one row per noun when a list field holds them; never one row for two numbered rules unless every
  field but the sources would match, the cost too (a build rule and a play rule on one amount differ in time:
  two rows; two rules on one amount with different costs: two rows). A rule whose bound another rule states
  as well, wider in time or place, at the same cost, adds no row: the wider Limit cites both, and each rule's
  statement names it (`check` limit-shadowed otherwise).
- A further number on the same amount with its own cost is a second Limit; "met in either of two ways" is one
  Limit with other ways.
- A table is a loop: one row per cell group that states something, written by a loop in the season file over
  `game_model.manualtext.find_table(...)` rows (or `table ... --out`), each statement quoting the row's
  `quote` and naming the rows that pass made.

**Done when** every one of the eight answers is in a field or in the reading log as a finding, and the
quote holds the words.

## Treating each kind of text

Every kind of text (definitions, notes and boxes, tables, figures, cross-references, exceptions, defaults,
values in parentheses, values per kind of event, intent, timed states, judged acts, disputes, ...) is a row of
`references/kinds-of-text.md`, with where it goes and the `patterns` words to ask. Look a kind up there
before you write its first row. Notes, boxes and examples are official; examples become Pass 9 scenarios.

## Keeping two authors consistent

Two careful readers still differ unless they share conventions. Use these exactly:

- **Ids**: `type.rulekey-short` in lower case: `limit.g107`, `req.h502-feet`, `limit.r504-motor-one`,
  `ach.pinned`, `thing.frame-outline`, `zone.start-area`, `award.auto-leave`. Lettered items add `-a`, `-b`.
  (The invented `example` uses descriptive ids; a real season uses rule keys, so two authors match.)
  Statements: `st.<rulekey>-<item>-<n>`, n in text order within the item (`st.g107-1`, `st.h502-a-2`; a
  section key keeps its dots: `st.6.4.1-a-1`).
- **Labels**: the official word, or the rule's headline, at most 100 characters; never a qualifier.
- **Positions** the figure numbers are Things `thing.<noun>-<n>` in its numbering (left to right as seen from
  the alliance's own station when the figure gives no numbers); element and part states
  `ach.<element or part>-<state>`; stores `store.<short>`.
- **Python names** in the season file never reuse a package word (`RED`, `BLUE`, `Count`, `Side`): prefix them
  (`PEN_RED`, `ZONE_START`). A comment holds a reading, never a meaning a field could hold.
- **Owners** come from the Pass 2 ledger, decided once.
- **Terms** (`explain Thing.term`): the name the manual prints for the row, so two authors' rows match.
  - A Thing, Zone, Piece or GROUPING whose row IS what a capitalised term names takes that term, copied as the
    glossary prints it (singular or plural as printed, not as your label has it), or as the section that
    defines it in capitals prints it.
  - A part, a space or a region the manual names only in ordinary words ("the top opening of the goal", "the
    space above the bar", "the vertical projection of the perimeter") is Blank.NOT_STATED; so is each copy or
    position you wrote as its own row when the manual's term names them all (the GROUPING of them, if any,
    carries the term).
  - One row of a type owns a term. A Zone and a Thing may share one when the term names a place as well as the
    thing that marks or bounds it (the field as "a carpeted area"; a line robots must overlap).
  - An Award takes its scoring table row's own cell: the first cell of that row that is not merged over other
    rows, as printed; a cell that runs on into its criterion ("BONUS - at least 4 ...") is cut before the dash,
    and a footnote mark is dropped. Awards split from one row by period or by case share the term; their
    credit periods tell them apart.
- **One form per fact** (`check` one-form and needed): the field's long size is a DEPTH, its other a WIDTH; the
  robot's height is a HEIGHT (measured as if resting on a flat floor), never a TOP_ABOVE the floor; a bound on
  the starting configuration holds at Stage.MATCH_START (add INSPECTION when the rule is also checked there); an
  extension beyond the perimeter is measured from the perimeter Thing (`reference` Copy of it), not from a Zone
  of its projection.
- **Kinds of event**: one EventKind per kind the manual names (`event.<short>`), plus `event.other` for the
  rest only when the general value has no kind of its own (`patterns kind of event`; a log at an ordinary event
  names it, as a log naming no kind gets no number for such a value). A threshold's `at_least` is the value the manual
  gives first (its general or lowest level of event); `instead` entries follow in the manual's order, each
  combined case ("at championships, after the bonus") last.
- **Tie-breaks**, in order, when two places seem to fit:
  1. the plainest reading of the words, never a stricter or kinder one;
  2. a typed field over words (a Copy, a condition, a state, a bound) whenever one can say it;
  3. a number a program could check is a Limit, even if people also judge it;
  4. the first branch that fits in the guide's WHERE A RULE GOES order;
  5. the row the `patterns` line names, over one you invent.
- **The reading log** (comments in the season file, `# READING:` at the row): every place you chose between
  two readings, every "and"/"or" you resolved, every number read from a figure's image, and every finding (a part
  with no field). One line each, with the rule key.

A second author should be able to read your ledger and log and predict your rows.

## When something does not fit

1. Re-read the provision, then `patterns` with two or three of its words. If the manual's nouns find
   nothing, search by what the part is, in general words: `patterns exception`, `patterns state of its own`,
   `patterns excused`, `patterns only`, `patterns per`, `patterns stored`, `patterns paired`, `patterns field
   element`. Then `explain` the closest type.
   For a quality of one copy of a part: `patterns provided`, `patterns selector`; for time: `patterns any point`,
   `patterns window`; for a state built from others: `patterns same piece`, `patterns how many`, `patterns
   setting`, `patterns one step`; for weight: `patterns supported`; for a forbidden part or piece state:
   `patterns forbid`; for "at most one per place": `patterns max.`; for "or" and "and" between facts of
   different kinds: `patterns any of`, `patterns and again`; for a grace after one end: `patterns which end`;
   for an act only officials tell apart ("grab", "strike"): `patterns grab`; for holders: `patterns per breaker`.
2. Try the eight questions again: most "no place" findings are a part assigned to the wrong question.
3. If the way you found makes you write the same number twice (a threshold once per case, a value copied onto
   each row, the same points once per position), it is the wrong way: search `patterns same number`,
   `patterns case`, `patterns setting`, `patterns port`; a field holds it once. This rule wins over any pattern
   that seems to ask for one row per position or per kind: positions are for values or pairings that differ by
   position. Four repeats are the forms themselves, not findings; write the pattern's name in a reading line
   at the second row and go on:
   - a value a table states for each of several bands (a merged cell over rows with different conditions: one
     Limit per band, `patterns merged`);
   - a zone's heights as the two Limits `robot` checks (`patterns within`);
   - an award's value once per case of the state that decides which periods pay it (the scoring event once
     per case, an Award per paying period of each case, one threshold counting them all: `patterns active`);
   - one bound that two rules state at different times or with different costs, a build rule and a rule at
     the start or in play (one Limit per rule, each with its own time and cost: `patterns same bound`).
   Any other number a pattern makes you write twice is a GUIDANCE finding: report it with the pattern's
   words.
4. If a part still has no field, do not hide it in a label or a quote: log it as a finding. A Gap is only for
   a rule nobody needs to calculate or check with; a rule a reader needs is a roadblock to report. A pattern
   that sends a qualifier to words for a rule readers calculate with (points, a threshold) is a finding too.
   So is a pattern whose form fails the case question, or two patterns that name different places for one
   phrase: read the rule the phrase points at ("see X") first, take the form that decides the case as the
   manual does, and report the other as GUIDANCE.
5. **Name the layer that failed** (`references/statements.md`): READING (the text was misread: a lost fraction,
   a missed note or table cell), STATEMENT (the provision would not split into clean statements), PLACEMENT (a
   clean statement has no type or field), or GUIDANCE (a place exists, but this skill and `patterns` did not
   lead there). Put it in the statement's finding and one line in your progress notes: rule, layer, what you
   tried. A roadblock report says its layer first. Before calling it PLACEMENT, go through `references/checking.md`, "Found missing,
   then found": every form there was reported missing before it was found.
6. **A rule only partly placeable**: write the rows of every statement that has a place, in the season, and
   give only the statement that has none its finding (no rows). Never hold the rest back in attempt files.

## Reporting

Report counts from `todo` and from the statement check, the scenarios and their answers, every finding with
its layer (counted per layer), and every Gap with why no row could hold it.

## More detail

- `references/manual-conversion.md` and `references/manual-format.md`: Pass 0's procedure and the exact format
  of manual.md (the coordinator's converter, `scripts/`; never edited by a writer).
- `references/stock-list.md`: everything Pass 2 takes stock of, item by item, with the `patterns` words.
- `references/kinds-of-text.md`: every kind of text and where it goes, with the `patterns` words to ask.
- `references/walkthrough.md`: provisions from the invented example game split with the eight questions.
- `references/checking.md`: the behaviour checks, their forms, and the mistakes earlier readers made first.
- `references/statements.md`: the statement format, its closed words, how to split, the check, the layers;
  `references/example_statements.jsonl` a worked ledger; `references/check_statements.py` the check.
