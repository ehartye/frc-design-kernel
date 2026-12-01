# The statement ledger: from the manual's words to rows

Between reading a provision and writing rows, write its **statements**: one record per obligation, prohibition,
limit, permission, fact or value, with fixed fields and closed word lists. The manual stays the authority: a
statement holds the manual's exact words plus typed answers, never a paraphrase that rows then follow. Every
in-scope numbered rule has statements; every in-scope statement names the rows it became, or a finding.
`check_statements.py` (this folder) reports what is missing. A worked ledger for the invented example game is
`example_statements.jsonl` (it covers six rules on purpose, X114's allow-list with `among` and X117's judged act among them; the
check lists the others as NO_STATEMENTS).

## The file

`season/statements.jsonl` beside the season file: JSON Lines, one statement per line, every key present (null
or [] when empty). Write a rule's statements just before its rows (Step 6), in whichever pass enters it. A
table is a loop over `python -m game_model table manual/manual.md "Table N-M"` (or `game_model.manualtext.
find_table` in Python): each row has its `page`, its `values` (a merged cell filled into every row and column
it spans; a cell's separate entries in `entries`, split where manual.md prints `<br>`) and its `quote` (that
row's own printed words in reading order, a merged cell only in the first row it spans, always in the text the
check reads). The same loop writes each row's statement (quote = the row's `quote`) and its rows together, so
they cannot drift; that is not "appending rows by script": each statement names the rows its own loop pass
made. Never write a table reader of your own (a private one glued `<br>` entries and lost row pages). Helper rows this rule makes (a noun, a size, a window it
names) go in the `rows` of the statement whose words name them, never all on the rule's first statement. A row
another rule made that this statement only uses (a period, a zone, a penalty kind) is never in `rows`: name it
in `object` or `when` (every earlier reader's first ROW_NOT_CITING came from this). A probe's statements use the
season's planned ids and go straight into `season/statements.jsonl`, so Pass 7 does not write them again: check
them against the probe file, `check_statements.py season/statements.jsonl scratch/probe.py --rules KEYS`. A
definition that only repeats a word of the package itself ("REPEATED describes actions that happen more than
once") names that word in `rows` (`"Trigger.REPEATED"`): what it became is the package's own meaning.

`statement_kit.py` (this folder) writes the ledger from Python with every key present: `st(...)`, `num(...)`,
`write(path, statements)`; it fills defaults only. Quotes come from `python -m game_model quotes
manual/manual.md --out season/quotes.json` (the same text the check reads: markup removed, struck-out words
dropped, a table's cells in reading order, a `<br>` read as a space, a paragraph a page marker splits joined
again, so a quote over a page break matches); mark a cut with `...`. A glossary entry is a row of the glossary
table: its page is that row's `page`.

**Tracing.** A row is traced when a statement of a rule it cites names it anywhere: `rows` (what it became),
`subject`, `object` or `when` (what it uses). A row citing two rules holds a fact from each (Pass 8), so a
statement of each names it; a row that cites a rule it only points at should not cite it. Never append rows
to statements by script to clear UNTRACED: each untraced row is a question (which words made it?). A loop
that makes the statement and the rows of one sentence or one table row in the same pass is the right form, and
so is a loop that names, in a section sentence's statement ("during every match of the event"), every row that
cites that section: it selects rows by what they cite, it does not append rows to clear a count (`statement_kit.citing(season file, key)` lists them, group members
included). The lettered
items of one only-contacting list ("may only be contacting: A. ..., B. ...") are statements of their own when
they name different things; each names in `rows` the state that holds the list (the union, with cases).

## The fields

| Key | Holds | Closed list |
|---|---|---|
| `id` | `st.<rule key>-<item>-<n>` in lower case: `st.x116-2`, `st.x113-a-1`; a key with dots keeps them (`st.6.4.1-a-1`), a key with spaces or brackets takes `-` (`st.table-7-2-1`); n counts statements of that item in text order | |
| `rule` | the key as printed (`X116`, `Table 7-2`, `6.4.1`, `X113 (box)`); the season has a Source with that key | |
| `item` | the lettered item (`A`), or `""` for the rule's own sentences | |
| `quote` | the exact words of this one statement, a sentence or the part of one that states it; `...` only where words are dropped | |
| `read_from` | where the words came from | `TEXT` (as manual.md has them, markup removed: a table cell, a box and a fraction are text), `IMAGE` (read from a figure's image: a label or number printed only on the figure) |
| `modality` | what kind of statement | `MUST`, `MUST_NOT`, `MAY`, `ONLY_THESE`, `IS`, `EARNS` (below) |
| `subject` | id of the row that must obey, is measured, or is defined: the planned id under the skill's id conventions | |
| `act` | the verb or measure in the manual's words (`be tall`, `contact`, `earn`). For people | |
| `measure` | a `Measure` word when there is a number (`python -m game_model explain Measure`), else `""` | the package's Measure words |
| `number` | null, or `{"least", "most", "unit", "edges"}`: exact strings (`"1.2"`, `"1 3/4"`, `"9/8"`, or null), a unit the package knows for that measure (`"in"`, `"m"`, `"items"`, `"match points"`) | `edges`: `ALLOWED`, `BREAKS` |
| `object` | ids of the rows it acts on or names (what is touched, scored, used, excluded); `id:SIDE` when the rule names whose copy, or reads a state from another alliance's side (`thing.bin:OPPONENT`, `ach.ball-scored:OPPONENT` for "a ball scored in an opponent's bin"); "another robot that itself qualifies" is the state's own id with its side | SIDE: `OWN`, `OPPONENT`, `ANY` |
| `among` | (may be left out: `[]`) for ONLY_THESE, ids of the kinds the list ranges over (`["thing.motor"]` for "only motor kinds M1 and M2"); the Requirement's `among` holds the same | |
| `conditions` | `[{"kind", "words"}]`: when the statement applies, each in the manual's words; for a state being defined, also a time inside its definition (TIME), what must hold for an occurrence to begin when it then runs on other conditions (STARTS: 'the count begins at a pin'), what pauses it until a stated resumption or end (PAUSES: 'once 2 m apart') and what resumes it ('until the pinning robot moves back', 're-pins': RESUMES), and what ends it for good (ENDS). A plain 'pauses while apart' with no stated resumption is a STATE or PLACE condition. Weight borne ('supported by', 'fully supported by', 'resting on', 'suspended from') is SUPPORT, never CONTACT. Cases joined by 'or' ('A. touching the shelf, or B. held up by a crate on it') each carry `"case"` (`"A"`, `"B"`): the statement holds when the conditions with no case all hold and those of one case do; its row holds one AnyOf | `PLACE`, `CONTACT`, `SUPPORT`, `AMOUNT`, `STATE`, `TIME`, `STARTS`, `PAUSES`, `RESUMES`, `ENDS`, `MATCH_LEVEL`, `EVENT_KIND` |
| `holds` | (may be left out) for IS defining a state: how its time works. Ask when the rows that use it are checked | `WHILE` (only while its conditions hold), `ONLY_IN` (only in its time, used then: Observed.when), `EVER_IN` (from its first moment in its time to the end: ever_in), `FIXED_AT` (tested once: decided_at) |
| `groups` | (may be left out) for a state defined by a count: how many times it holds ('3 adjacent slots make a chain; a crate counts in one'). The row's Measured.groups holds the same | `WHOLE` (once per holder copy), `SETS` (once per set of the number), `RUNS` (once per run of neighbouring copies) |
| `demand` | (may be left out only when not a MUST or MUST_NOT with no number that became a Requirement) what the WORDS themselves demand or forbid, one or more: the Requirement's `demands` must be of exactly these kinds. CONTACT only for touching itself ('may not touch', 'contact'); an act done through contact that only officials tell apart ('grab', 'grasp', 'attach to', 'become entangled with', 'strike', 'initiate contact') is JUDGED: its row has no demand (or InState of a judged state other rows name), and the contact it needs is a CONTACT condition of the statement and the row's `conditions` (`patterns grab`). A MUST_NOT's demands are enough to break it | `PLACE` (InZone), `CONTACT` (Touches), `SUPPORT` (Touches with support), `STATE` (InState), `EFFECT` (Causes), `JUDGED` (none) |
| `exceptions` | `[{"kind", "words"}]` | `LEFT_OUT` (things or pieces not covered), `EXCUSED` (qualities that excuse a break), `ELSEWHERE` (a complementary case or another rule: its own statement) |
| `consequence` | `{"kind", "words"}`: the violation line or cost words, copied | `STATED`, `NONE` (no cost: a fact, a value, a build rule), `ELSEWHERE` (another rule or section sets it) |
| `when` | Stage words or period ids; `[]` for a fact with no time | `INSPECTION`, `MATCH_START`, `WHOLE_MATCH`, `AFTER_MATCH`, `ALWAYS`, or `period.<id>` |
| `scope` | the statement's scope call: an out-of-scope rule's statements are out too; an event sentence inside an in-scope rule ("carried into later matches") is `OUT_EVENT` with no rows | `COVERED`, `OUT_EVENT`, `OUT_NOT_A_RULE` |
| `rows` | ids of the rows it became; each cites the rule; a package word (`Trigger.REPEATED`) for a definition the package already holds | |
| `finding` | null, or `{"layer", "note"}` when no row can hold it (or a part of it) | `layer`: `READING`, `STATEMENT`, `PLACEMENT`, `GUIDANCE` |

**Modality.** `MUST`: an obligation or a bound ("must", "shall", "at most 1.2 m"). `MUST_NOT`: a prohibition
("may not", "no robot may"). `MAY`: a permission ("may also be fitted", an exception that allows). `ONLY_THESE`:
an allow-list ("only motor kinds M1 and M2"). `IS`: a fact or definition (a size, a count, what a penalty gives,
what a state means, "is considered", how penalties add up). `EARNS`: a value earned (points, ranking points,
credit). The modality points at the row type: `MUST`/`MUST_NOT` with a number is a Limit, without one a
Requirement; `ONLY_THESE` a Requirement ONLY_THESE; `IS` a Thing, Zone, Piece, Dimension, Penalty, AddsUp or a
state's definition; `EARNS` an Award with its Achievement. The conditions' kinds are the rows' condition kinds
(PLACE InZone, CONTACT Touches, SUPPORT a Touches with `support` SOME, ALL or HANGING, AMOUNT Measured, STATE InState; conditions
with a `case` one AnyOf of the cases; TIME the state's `when`, `ever_in` or
`decided_at`, as `holds` says; STARTS its `begun_by`; PAUSES and RESUMES a Pause in its `pauses`; ENDS its
`ended_by`; MATCH_LEVEL and EVENT_KIND the rows' `levels` and `events`);
`LEFT_OUT` is `excludes`, `EXCUSED` is `allowance`; `consequence` becomes Tiers.

## Splitting into statements (so two writers write the same ones)

One statement has one modality, one subject, one number (or none) and one set of conditions. So:

- **Split** at "and" joining two demands or two facts ("Minor 3, major 7": two IS); at each lettered act in "may
  not: A. ..., B. ..." (each forbidden alone); at "or" between bounds that hold in different circumstances ("at
  most 1.2 m, or 1.6 m with bumpers in its dock": two MUST, the first with an ELSEWHERE exception); at each
  value of a scoring table (one EARNS per value, per period column).
- **Do not split** a list of nouns under one demand (they go in `object`), "or" between things touched (one
  CONTACT condition), "or" between cases of a definition or a condition (one statement, each case's conditions
  tagged `"case"`: one AnyOf), "and" between facts that raise one cost together ("if strategic and again
  later": one statement, both STATE conditions: one AllOf in the tier), or an exception from the statement it excepts (it is an `exceptions` entry, and a
  statement of its own only when it states its own number or demand: ELSEWHERE).
- **Demand, act and condition.** Of a lettered act ("A. grabbing"), the statement's quote is the item with the
  lead-in it completes ("prohibited from ... interaction with field elements ... A. grabbing"), its `demand` what
  the verb itself is (JUDGED for "grabbing"), and the elements it is done to a CONTACT condition: the row is then
  MUST_NOT, no demand, that Touches in `conditions`. Test: does every case the row's demand holds in break the
  words? A robot driving on the carpet or brushing a rail must not.
- **Whose view.** A definition is written once, from the side of the one it is about ("scored in a bin": the
  bin's owner). A rule that uses it from the other side ("scored in an opponent's bin") names it in `object`
  as `id:OPPONENT`; "that robot" inside a piece state's definition is the robot bare (`thing.robot`), "a robot
  of that alliance" `thing.robot:OWN`. Never a second, mirrored definition.
- **A definition** is IS; each number inside it is an IS statement with its number. **A note or box** gets
  statements of its own (`rule` the note's key, or the rule's when the season has no Source for the note).
  **A cross-reference** ("see X") stays in the quote; the statement holds what this rule says. **A rule that
  only permits** is MAY, and its rows are the rows of the rule it loosens (which then cite both).
- **Out of scope**: one statement per out-of-scope rule is enough, scope OUT_EVENT or OUT_NOT_A_RULE, no rows;
  its reason is the `# READING:` line at its Source.

## Checking

    python skills/season-rules-breakdown/references/check_statements.py season/statements.jsonl season/season.py --manual manual/manual.md

For a probe, add `--rules KEY ...` (the probed rule keys): NO_STATEMENTS and UNTRACED then count only those.
`--only UNTRACED UNQUOTED` lists only those kinds, every item in full (every row id, every paragraph's words);
the counts stay whole. Never write a listing of your own. UNQUOTED is answered paragraph by paragraph: read each
at its page; one that states a fact, a number or a demand gets its own statements and rows; only background
(how lights look, what officials do) may share one OUT_NOT_A_RULE statement per section, its quote a piece of
each paragraph cut with "...". A loop may write that statement from the `--only UNQUOTED` list after you have
read every paragraph on it, never before.

| Kind | Means | Fix |
|---|---|---|
| FORMAT | a key missing, a word outside its list, a number or unit the package refuses | the field |
| NO_STATEMENTS | an in-scope numbered rule with none | write its statements |
| NO_ROWS | an in-scope statement with no rows and no finding | write the rows, or the finding |
| UNKNOWN_ROW | a row id (rows, and once rows exist subject, object, when) the season does not have | the id |
| ROW_NOT_CITING | a row named that does not cite the statement's rule | add the Source to the row, or name the right row |
| SCOPE_MISMATCH, OUT_WITH_ROWS | an in-scope statement of a rule marked out of scope; an out-of-scope statement names rows | one scope call per sentence |
| QUOTE_NOT_IN_TEXT | read_from TEXT, but the words (each piece between `...` cuts, in order) are not in manual.md's text with the markup removed (`**`, `<sup>`, the `> ` of boxes, table tags; struck-out words dropped) | copy exactly from `quotes`, or IMAGE when read from a figure |
| ROW_DIFFERS | a MUST or MUST_NOT statement's number is the bound of none of its Limits of that measure (own bounds or an `or_meets` way; least 0 counts as no least), an ONLY_THESE statement's `among` differs from its Requirement's, a defining statement's `holds` (or a STARTS, PAUSES, RESUMES or ENDS condition) differs from its state's time (`begun_by`, `pauses`, `ended_by`), its `groups` from the state's Measured.groups, or its `demand` from its Requirements' demands (a demand of a kind the words do not state: wider than the rule; or a kind they state that no row demands) | the statement or the row: one of them misread the words |
| UNTRACED (information) | rows citing a rule that none of its statements names in rows, subject, object or when | name each row in the statement whose words made or use it (Tracing, above) |
| LABEL_NARROWS (information) | a robot, person or piece state whose label narrows ("not", "only", "besides", "until") but which has no conditions; a part, equipment, person or group Thing whose label narrows which items it is ("non-", "solely", "other than", "or less", "max.", "excluding") and has no `leaves_out` | type it (`patterns not touching`, `patterns besides`, `patterns quality`, `patterns holder`, `patterns excluding`); a judged quality or a product name: log it |
| DEMAND_UNSTATED (information) | a MUST or MUST_NOT with no number that became a Requirement, with no `demand` | write the `demand` words |
| FINDINGS (information) | statements with a finding, counted by layer | the report lists them |

**Done when** every kind but FINDINGS is 0 (UNTRACED too, at the finish), every LABEL_NARROWS is typed or has a
reading line, and every finding is in the report.

## When a writer struggles: name the layer that failed

| Layer | It failed when | Typical cases | What to do |
|---|---|---|---|
| READING | the text was misread: a lost fraction, a symbol, a table cell, a struck word, a missed note or box | "11 in." where manual.md has `11⅛ in.` or `11 <sup>1</sup>/<sub>8</sub>`; a cell read from the wrong row (count `rowspan`/`colspan`); `~~words~~` read as live; a `> **Box**` beside the rule skipped | re-read manual.md at the rule's page marker; a figure's numbers from its PNG (read_from IMAGE) |
| STATEMENT | the provision would not split into clean statements | two demands that cannot be told apart; an "and/or" with two readings; "it" or "such" with no clear referent | write the reading you chose (`# READING:`), or the finding |
| PLACEMENT | a clean statement has no type or field, after `patterns` and `explain` | a number that grows with a measured amount | a finding; a roadblock if a reader must calculate with it, else a Gap |
| GUIDANCE | a place exists, but the skill and `patterns` did not lead there | found only from an error message, by trial, or late | the finding names the words you searched (`patterns ...`) |

A form that passes every check but decides the case question wrongly is not a place: try the other forms the
search turned up (the patterns for "only then", "at that moment", "from then on"; for "pause" and "ends"; for
"each other" and "either robot") before calling it PLACEMENT, and name the pattern that misled you (GUIDANCE)
either way. A case with a third robot nearby ("apart from the one it pins, while another stands close") is the
usual test of a state between two robots; a count above the threshold (three robots where two earn it once) of
points per item; of a count in groups, items that make no group ("1, 2, 4, 5") and a long run ("1-7"), scored
from a log; and, for a timed state, timelines worked from the manual ("pin 1 s, back off 1 m for 2 s, pin 1 s";
"the pinned robot comes back"; "a re-pin after 4 s"), then run through `timeline FILE STATE CASE.json`. Two
earlier rounds' pin forms passed every check and failed only on a timeline: one case per way the count can
pause, resume or end is the least.

Write the layer in the statement's `finding`, in the progress notes (one line: rule, layer, what happened)
and in the report. The layer says what must change: READING and STATEMENT are the writer's or the method's,
PLACEMENT the model's, GUIDANCE the skill's or the patterns'.
