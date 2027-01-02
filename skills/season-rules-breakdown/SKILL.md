---
name: season-rules-breakdown
description: Breaks one robotics-competition game manual down into a game_model season file, pass by pass, so that two agents reading the same manual write the same rows. Covers what to take stock of first, the order of passes, how to split one provision into its parts, how to treat definitions, notes, tables, figures, cross-references, exceptions and defaults, how fine to split, and how to check the work as you go and at the end.
when_to_use: Use when starting a new season's rules, describing or entering a game manual in game_model, turning a rulebook into rows, filling in or finishing a season file, or reviewing a season before it ships in a kernel pull request. Trigger phrases include "new season", "describe the manual", "enter the rules", "break down the manual", "write the season file", "rulebook to data model".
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
| 10 | Finish | `check` clean; `todo` NOT_ENTERED, NAMED_ONLY, NO_SOURCE 0; the statement check clean; simulation compatibility checked |

Detailed step-by-step instructions live in the companion references:

- **Passes 0–10 walkthrough:** `references/passes.md` (read the current pass before starting it; complete each pass's check before advancing).
- **Splitting provisions & tie-breaks:** `references/splitting-and-conventions.md` (eight questions, splitting granularity, ID/label/reading-log conventions, and what to do when a rule does not fit).

## Quick workflow summary

1. **Pass 0–2:** Convert `manual.pdf` → `manual/manual.md` (if needed), learn the format via `guide`/`types`/`example`, take stock in a ledger, and probe the 5–10 hardest provisions first in `scratch/probe.py`.
2. **Pass 3–6:** Write Sources/Document + scope reasons, then Game/Periods/Penalties/EventKinds, then Things/Zones/Pieces/Dimensions/Supplies/Routes, then States/Scoring/Awards/Caps. Check `score` on a hand-worked match log.
3. **Pass 7–8:** In manual order, write statements into `season/statements.jsonl` **before** rows; trace every row back to its statement; resolve cross-references, `CostOnRules`, `Exclusive`, and `Waive`.
4. **Pass 9–10:** Verify every rule kind with hand-worked behaviour checks (`robot`, `cost`, `applies`, `timeline`), clear `todo --manual` and `check_statements.py --manual`, and ship snapshots via `python -m game_model snapshot`.

## Reporting

Report counts from `todo` and from the statement check, the scenarios and their answers, every finding with
its layer (counted per layer), and every Gap with why no row could hold it.

## Measuring agreement

Compare answers, robot verdicts, scored logs and refereed streams with manual-written anchors by term.
Run `references/compare_seasons.py` using the anchor formats in `references/agreement.md`.

## More detail

- `references/manual-conversion.md` and `references/manual-format.md`: Pass 0's procedure and the exact format
  of manual.md (the coordinator's converter, `scripts/`; never edited by a writer).
- `references/stock-list.md`: everything Pass 2 takes stock of, item by item, with the `patterns` words.
- `references/needed-facts.md`: terms, part roles, crediting events, the document's location, digest and cutoff,
  NotStated rows, and one form per fact (what `check`'s needed, term and one-form checks ask).
- `references/kinds-of-text.md`: every kind of text and where it goes, with the `patterns` words to ask.
- `references/walkthrough.md`: provisions from the invented example game split with the eight questions.
- `references/checking.md`: the behaviour checks, their forms, and the mistakes earlier readers made first.
- `references/statements.md`: the statement format, its closed words, how to split, the check, the layers;
  `references/example_statements.jsonl` a worked ledger; `references/check_statements.py` the check.
