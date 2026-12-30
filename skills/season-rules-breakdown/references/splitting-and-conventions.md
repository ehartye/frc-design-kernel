# Splitting provisions, author conventions, and handling misfits

Reference procedures moved from `SKILL.md` to keep the top-level skill concise.

## Contents

- [Step 6. Splitting one provision into its parts](#step-6-splitting-one-provision-into-its-parts)
- [Treating each kind of text](#treating-each-kind-of-text)
- [Keeping two authors consistent](#keeping-two-authors-consistent)
- [When something does not fit](#when-something-does-not-fit)

---

## Step 6. Splitting one provision into its parts

Ask these eight questions of the provision (text, items, note, box, table, violation line). The answers are
the statement's fields (`references/statements.md`): write the statements before writing rows. Each answer
then has a row field; `guide` and `patterns` say which.

1. **Who or what** must obey, or is measured? (actor; subject; a group the rule names)
2. **Which kind of demand?** A number a program could check (Limit), or a judgment (Requirement); "only
   these" (an allow-list: of which kind of item? that kind is `among`, the statement's `among` too; a member
   allowed only in one act is that state on the list; one kind has one allow-list, each forbidding what it does
   not list, so "shall not be modified, except as follows" on a kind already allow-listed by model is
   `patterns modified`: a MUST_NOT, exempt parts in `excludes`, statement `demand` JUDGED); a state that must or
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
- **Terms, event levels, roles, crediting, one form per fact**: as `references/needed-facts.md` says.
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
   position. Four repeats are the forms themselves, not findings (a reading line names the pattern): a value
   per band of a merged table cell (`patterns merged`); a zone's heights as the two Limits `robot` checks
   (`patterns within`); an award's value once per case of the state that decides which periods pay it
   (`patterns active`); one bound two rules state at different times or costs (`patterns same bound`). Any
   other number a pattern makes you write twice is a GUIDANCE finding: report it with the pattern's words.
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

