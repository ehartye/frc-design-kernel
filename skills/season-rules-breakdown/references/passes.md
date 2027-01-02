# Detailed pass procedures (Passes 0–10)

Reference procedures moved from `SKILL.md` to keep the top-level skill concise.

## Contents

- [Pass 0. Convert the manual](#pass-0-convert-the-manual-first-before-anything-else)
- [Pass 1. Learn the format](#pass-1-learn-the-format-about-30-minutes)
- [Pass 2. Take stock before writing](#pass-2-take-stock-before-writing-the-inventory)
- [Pass 3. Sources and scope](#pass-3-sources-and-scope)
- [Pass 4. Clock and penalties](#pass-4-clock-and-penalties)
- [Pass 5. Named things, zones and pieces](#pass-5-named-things-zones-and-pieces)
- [Pass 6. States and scoring](#pass-6-states-and-scoring)
- [Pass 7. Rules, in manual order](#pass-7-rules-in-manual-order)
- [Pass 8. Cross-references, and costs on many rules](#pass-8-cross-references-and-costs-on-many-rules)
- [Pass 9. Behaviour checks](#pass-9-behaviour-checks)
- [Pass 10. Finish](#pass-10-finish)

---

### Pass 0. Convert the manual (first, before anything else)

You receive the manual as a PDF. Convert it into `manual/` exactly as `references/manual-conversion.md` says,
to its end: convert, describe every figure, embed, verify every table against its image, audit. Do not repeat
or shorten that procedure here, and never fix `manual.md` by hand; a converter failure is reported with its
message, never worked around by reading the PDF. From then on read only `manual/manual.md` and
`manual/figures/`; the PDF is never opened again.

**Done when** `python skills/season-rules-breakdown/scripts/manual_audit.py manual MANUAL.pdf` exits 0 and
prints `audit passed: manual.md is ready for use.` When `manual/manual.md` is supplied already converted (with `manual/figures/`), this pass is done: start at Pass 1.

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
  first, and nothing refused it. People of any team of one's alliance: `patterns partner` (a GROUPING).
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
owner, every item of `references/stock-list.md` has its entries or "none", and every probe either loads with `check` clean or is written up as a finding with the provision and what you tried.

### Pass 3. Sources and scope

Write the Document row and one Source per numbered rule (in or out of scope), plus one per section, table, figure
or glossary entry a row will cite (the Document's `location` and `sha256`: `references/needed-facts.md`).
`python -m game_model quotes manual/manual.md --out season/quotes.json` gives every numbered rule's words and PDF
page (from the page markers; markup removed, its boxes, items and tables included; the same text the statement
check reads), in UTF-8: write the Sources by a loop over it, never with a reader of your own;
`references/statement_kit.py` writes the ledger the same way. A table, a glossary entry or a table cited as a
Source takes its words and page from `table` (a glossary row's page is that row's own).
Quote the words exactly; keep the key as printed. A very long rule: quote every sentence a row needs and its
box, marking each cut with "...", never a paraphrase. Words printed only on a figure (a label, a number) are
read from its PNG and quoted with read_from IMAGE. Mark out-of-scope sources now (`explain Coverage`), each with its `# READING:` reason. A box or note inside an
out-of-scope rule that an in-scope rule points at gets a Source of its own (`patterns box`).

**Done when** `todo FILE --manual manual/manual.md` shows NO_SOURCE 0 and every OUTSIDE has the reason from your ledger.

### Pass 4. Clock and penalties

Game, the Periods (phases tile the clock; a pause or a delay between phases is a phase with no
control; named stretches with values of their own are windows), every Penalty kind, and every EventKind from
the ledger. Write these first even if the manual states them late; `Game.evidence_cutoff` as
`references/needed-facts.md` says. A Penalty row citing the rule that names it does not enter that rule: `todo`
shows it NAMED_ONLY until its demand is written.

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
`part_of` every holder it may sit on, or nothing counts it (`patterns per breaker`). Give each row its `term`,
and the perimeter, the bumpers, the battery and every part a robot mass limit leaves out their part roles, as you
write them; a size of a role the manual never bounds, or a piece's weight it never gives, is a NotStated row with
its reason (`references/needed-facts.md`; `check`'s needed list, `explain Need`).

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
groups (`patterns adjacent`). Write each definition from the
side of the one it is about (its own goal, robots of its alliance, that robot bare in a piece state); rules
that use it from the other side name Copy(state, OPPONENT), never a mirrored copy.

**Order inside the pass:** go through the scoring sections in manual order writing the states, then write
the Awards and Caps when you reach the scoring table, which usually comes after the states it values; a
state's value never waits in a quote. A footnote "may increase" beside numbers the table states leaves the
numbers as they are (`patterns may increase`). Each Award takes its `term` (its scoring row's own cell) and,
with credit periods, its `credit_event` from the words that say when an occurrence counts.
Use `references/needed-facts.md` for paid terms and per-copy Caps, and `explain CreditEvent` for timing.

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

**Done when** a text search of the manual for "rule", "per ", "see ", "section", "any rule" finds no pointer without a place.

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

`check` clean (`needed` included: each needed fact stated, or NotStated with its reason) and every note it prints
answered (fixed, or a reading line); `todo --manual` NOT_ENTERED 0, NAMED_ONLY 0, NO_SOURCE 0; the statement check
with `--manual` clean, UNTRACED, UNQUOTED and DEMAND_UNSTATED 0 included (`--only KIND` lists one kind in full)
(each listed item has its statements, or one OUT_NOT_A_RULE statement whose quote holds a piece of each background
paragraph, cut with "..."), every LABEL_NARROWS typed or with its reading line; every Gap re-read against `patterns`
(keep one only if no row can hold the meaning and nobody needs to calculate with it); the reading log complete. Then
report. On the requester's approval the season ships with the kernel: `python -m game_model snapshot FILE --out
seasons/NAME/snapshot.json` (refused unless `check` passes and every source is entered; `guide`, WRITING A SEASON),
in a kernel pull request that lists every amended row with its manual source, as does every later change. Run
`python -m frc_design_kernel.trials.season_compatibility seasons/NAME/snapshot.json --no-smoke --strict` to audit
piece geometry, supplies, preload options, scoring and ranking-point paths, start poses, endgame awards, phase
windows, and analytical expectations before shipping (re-run without `--no-smoke` once field geometry exists). Then
its field geometry: `references/field-geometry.md`.

