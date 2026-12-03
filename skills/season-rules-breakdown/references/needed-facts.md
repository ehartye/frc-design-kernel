# What every season must say: names, roles, crediting, the document

`check` reports a season that leaves out a fact the answers read (`explain Need` lists them; its `needed`, `term`
and `one-form` checks). This file says how to write each one so that two authors write the same row. SKILL.md
points here from Passes 3 to 6.

## The document and the cutoff (Passes 3 and 4)

When handoff includes a converted manual alone, put the publisher's URL, the input PDF's SHA-256 and its printed
edition marks in the brief. Verify these against the exact conversion input. They let another author identify
the edition after conversion strips the running headers.

- **`Document.location`**: the address its publisher gives for the manual, as the brief records it. The publisher
  may replace the file there with later editions: a reading line says the address may now serve a later edition
  than the copy you read. When no address is recorded anywhere you may read, Blank.NOT_STATED and a reading line;
  never an address from memory.
- **`Document.sha256`**: the digest of the exact PDF you were given (the brief's, or `sha256sum MANUAL.pdf`), so a
  reader can tell that file from another edition.
- **`Document.version`**: the edition or revision mark the manual prints (title page, running headers), copied as
  printed (a range of section revision marks, each section's mark); "not printed" when it prints none. Never empty,
  never a mark you made up. The converted manual drops running headers and footers, so read them in the PDF itself
  (the copy whose sha256 you record), or from the brief when it says what they print.
- **`Document.issued`**: the issue date the document prints (cover, running headers or footers, a revision table),
  read where you read the version. A manual that prints none is Blank.NOT_STATED, with a reading line saying where
  you looked; the sha256 then identifies the edition. Never a date from the PDF's metadata (it is not printed on the
  document), and never a date the text mentions for another purpose: the day the game was presented describes the
  first edition, not necessarily the copy you hold (`explain Document.issued`).
- **`Game.evidence_cutoff`**: yours to set: the last issue date of the documents you read (the manual, and any
  update or answer the brief hands you). When none of them prints an issue date, Blank.NOT_STATED with a reading
  line; the answers then say that no issue date is printed and that each document's sha256 identifies the edition
  read. Never guessed from a document's other dates (`explain Game.evidence_cutoff`).
- **`Game.name`**: the game's name as the manual prints it where its text names the game ("In CRATE DASH, 2
  ALLIANCES play": CRATE DASH), its capitals as printed, without a trademark or service mark and without the
  presenting sponsor. Cite the source that prints it (often the one the Game row already cites) and quote the line
  in a reading line. Blank.NOT_STATED only when no line names the game.
- **`Game.year`**: the year the manual's title names for its game, with a reading line quoting the title. With
  each manual's sha256 it is how an answers document says which season it is (`identity`), even when written from
  a file.

## Terms (Passes 5 and 6)

`term` is the name the manual prints for a row (`explain Thing.term`), so two authors' rows can be matched where
a rule number cannot tell them apart.

- A Thing, Zone, Piece or GROUPING whose row IS what a defined term names takes that term, copied as
  the glossary prints it (singular or plural as printed, not as your label has it), or as the section that defines
  it in capitals prints it.
- **Only a defined term is a term.** A defined term is one the glossary defines, or a capitalised name a section
  (not a numbered rule) introduces or defines: a definition list entry ("LOADING BAY: a 4 ft. wide area ..."), a
  sentence that says what it is ("The DOCK RAMP is the volume between ...", "T2 is the 6 middle SHELVES"), or a
  sentence that introduces the name, often with its short form in parentheses ("2 side DOCKS and a Shared (S-) DOCK"
  makes S-DOCK a term; "3 tiers: Tier 1 (T1), Tier 2 (T2) and Tier 3 (T3)" makes T1, T2 and T3 terms, each on the row
  that is that tier). Before you write a term, find that entry or sentence; when it is not the glossary's, quote its
  line in a reading line. These are not terms, so the row is Blank.NOT_STATED:
  - a capitalised run of defined words that no line introduces, however often it is printed: "NORTH LOADING BAYS" is
    NORTH plus LOADING BAYS, "T3 RAIL" a tier's short name plus RAIL (the row for that tier's rails takes "T3" when a
    section says "T3 is the ... RAILS", never "T3 RAIL"). A sentence that only uses the run ("pieces are staged on
    NORTH LOADING BAYS", "the top of the T3 RAIL is 4 ft. high") neither introduces nor defines it;
  - a name printed only inside a numbered rule ("may not reach into the SIDE DOCK OPENING"), however it is printed;
  - a mixed-case name: a product name, a heading, a figure caption.
  A reading line at the row names the defined words it joins, or says it is mixed case, and gives the line.
- A part, a space or a region the manual names only in ordinary words ("the top opening of the goal", "the space
  above the bar", "the vertical projection of the perimeter") is Blank.NOT_STATED. So is each copy or position
  you wrote as a row of its own when the manual's term names them all; the GROUPING of them, if there is one,
  carries the term. The answers name such a row through that group: its term and how many members it has, and its
  place among the members ("member 2 of 3") only where the manual orders them. A copy the manual itself defines
  apart takes that name instead.
- **A group's order is the manual's or none** (`explain Thing.ordered_by`). List a GROUPING's members in the order
  the manual lists them. Give it `ordered_by` (the source whose words list them in that order, also in its
  `sources`) only when a line lists the members themselves in order ("the bottom, middle and top shelves"; "levels
  1, 2 and 3"), and quote that line in a reading line. Copies the manual names only together ("1 of 4, 2 per
  alliance"), and members another list happens to follow (the bins under a row of hooks the manual lists left to
  right), are unordered: no `ordered_by`, and a reading line says no line orders them.
- One row of a type owns a term (`check` term). A Zone and a Thing may share one when the term names a place as
  well as the thing that marks or bounds it (the field as "a carpeted area"; a line robots must overlap).
- An Award takes its scoring table row's own cell: the first cell of that row that is not merged over other
  rows, as printed. A cell that runs on into its criterion ("BONUS - at least 4 ...") is cut before the dash; a
  footnote mark is dropped. Awards split from one row by period or by case share the term: their credit periods
  tell them apart.
- An Achievement an award pays takes the capitalised term the manual defines for that state or act, as printed
  (a glossary term; a level name a section prints). When the table names the occurrence it counts and the prose
  defines a qualifier for that occurrence, the paid Achievement takes the table's occurrence name.
  If the prose supplies no defined name and it is the only Achievement the scoring row's awards pay, it takes
  that row's own cell, as its Awards do. Cases of one state that share a row (the
  same act for the alliance that led and for the other) are Blank.NOT_STATED: the row's name belongs to the
  Awards.
- Write the rule you used in one reading line near the Document row, and a reading line at each row where you
  chose (a Zone sharing a Thing's term, a level name printed only in a table).

## Per-copy scoring ceilings (Pass 6)

Name the Thing or Zone with numbered copies in `Cap.each_copy_of`. A counted group can supply the numbers when
the manual identifies its targets in one shared sequence. Write one ceiling per target whose numbering starts
separately, with all credit periods that share that ceiling. In the hand-worked log, give two separately numbered
targets the same local copy number and check that both pay. Add a second occurrence on one copy and check that
its cap applies.

## Kinds of event (Pass 5)

An EventKind has no term: the answers name it by its `level` (`explain EventLevel`), a word the same in every
season. Read it from the words the manual sets the kind apart with (a table's column or footnote, "for District
Championship events"), and quote them in a reading line. A rest the manual sets apart from named levels ("events
other than the championships") takes the level that is left, citing the line that lists the season's levels. A
kind sorted by where events are held ("events held in country Z") is Blank.NOT_APPLICABLE; the answers cannot
name it, so `check` reports one they do name. Two kinds never share a level.

## Part roles (Pass 5)

`explain PartRole` lists the words. Give a role to the one Thing that plays it:

- the outline the rules call the robot's or the frame's perimeter (PERIMETER), the bumpers (BUMPERS), the battery
  (BATTERY), and every part a robot mass limit leaves out (BATTERY_CONNECTOR, LOCATION_TAG, OPERATOR_CONSOLE);
- one Thing per role, and one form for the battery: the battery row itself plays BATTERY. Its leads and its half of
  the connector are parts of it (`part_of` the battery), so a weight rule that leaves out "the battery and its half of
  the connector" leaves out the battery row, and a limit on the battery's own weight has a subject that plays
  BATTERY. Write no separate assembly row for the role;
- the robot itself plays ROBOT by its kind; never list it.

A row with a role needs a term too (Blank.NOT_STATED when the manual prints none for it).
For a weight limit that lists items to leave off the scale, use the robot as the subject and list those parts in
the Limit's `excludes`. A claim on that weight supplies the same exclusions.

## Sizes of a role (Passes 5 and 7)

The needed list asks for the starting perimeter and height, the height in play, the extension beyond the
perimeter at the start and in play, the bumpers' top and bottom heights in play, and the robot's mass. Each is a
Limit of that measure whose subject plays the role and whose `when` meets the stage.

- **One form per fact** (`check` one-form and needed): the field's long size is a DEPTH, its other a WIDTH; the
  robot's height is a HEIGHT (measured as if resting on a flat floor), never a TOP_ABOVE the floor; a bound on the
  starting configuration holds at Stage.MATCH_START (a bound that also holds at all times is one Limit, the wider,
  citing both rules: `patterns same bound`); an extension beyond the perimeter is measured from the perimeter
  Thing (`reference` a Copy of it), never from a Zone of its projection.
- **A size the manual never bounds** (no height limit once play starts) is a NotStated row (`explain
  NotStated`): its reason in plain words, what bounds it instead and where you looked (search the whole manual,
  not one section: "tall", "height", "above the floor", "extend"). Cite no source. A NotStated row citing only a
  numbered rule leaves that rule NAMED_ONLY in `todo`, and one citing a section is UNTRACED in the statement check
  until a statement names it.

## Other rows every season needs (Passes 5 and 7)

`explain Need` lists them: a DEPTH and a WIDTH Dimension of the FIELD Thing; each kind of piece's size (a Dimension
of it, of a part of it, or of a group it is in: "the same size as X" is X's Dimensions on edges both kinds share, or
on a GROUPING of both, never the number written twice) and its total (a Supply drawn from no other); and where a
robot starts (a Requirement on the robot at Stage.MATCH_START whose demands place it in a zone of the field, not
in a zone each robot carries such as its bumper band). A size the manual
does not give is a Dimension whose Band is all Blank.NOT_STATED, with a reading line.

Each kind of piece's **mass** is needed too: a MASS Dimension of the piece, or of a GROUPING it is in. A part's
weight is not the piece's. "The same size, shape and material as X" states no weight: weight is none of those, and
what sets the piece apart (tape, a marking) may add to it. When the manual gives no weight for a kind of piece, write
a NotStated row naming the piece (`piece`), Measure.MASS, role and stage Blank.NOT_APPLICABLE, and the reason in plain
words (what the manual says instead: "its weight varies"). Cite the section that describes the piece, and name the
row in a statement of that section, or the statement check reports it UNTRACED.

## Crediting events (Pass 6)

Each Award with credit periods takes `credit_event` from the words that say when an occurrence counts
(`explain CreditEvent`):

| The words | Word |
|---|---|
| a piece counted as it passes a sensor ("through the sensor array") | SENSED |
| "scored if it enters ...", no sensor named | ENTERED |
| a state kept once reached: "at any point during", or points removed if it is undone and restored if reached again | REACHED |
| a state assessed at a moment after the period ("at the end of", "N s after the timer shows 0") | CHECKED |
| a threshold or result (no `during`) | Blank.NOT_APPLICABLE |

Write the passage you read it from in a reading line at the Award.
